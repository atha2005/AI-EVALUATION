"""P3-019: Persisted run state transition helper.

Enforces the canonical state machine:

    PENDING → QUEUED → GENERATING_TESTS → EXECUTING
            → EVALUATING → AGGREGATING → COMPLETE | FAILED

Any other transition raises ``InvalidTransitionError``.  Every transition is
persisted through ``RunRepository`` and returned as the updated ``EvalRun``.

Usage (inside an async context with a live DB session)::

    from app.services.run_state import RunStateMachine

    machine = RunStateMachine(session, org_id="org_abc", run_id="run_xyz")
    run = await machine.transition("QUEUED")
    run = await machine.transition("GENERATING_TESTS")
    ...
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.db_models import EvalRun
from app.repositories.run_repository import RunRepository


# ---------------------------------------------------------------------------
# State definitions
# ---------------------------------------------------------------------------

TERMINAL_STATES: frozenset[str] = frozenset({"COMPLETE", "FAILED"})

# Allowed forward transitions (source → allowed targets)
ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    "PENDING": frozenset({"QUEUED", "FAILED"}),
    "QUEUED": frozenset({"GENERATING_TESTS", "EXECUTING", "FAILED"}),
    "GENERATING_TESTS": frozenset({"EXECUTING", "FAILED"}),
    "EXECUTING": frozenset({"EVALUATING", "FAILED"}),
    "EVALUATING": frozenset({"AGGREGATING", "FAILED"}),
    "AGGREGATING": frozenset({"COMPLETE", "FAILED"}),
    "COMPLETE": frozenset(),
    "FAILED": frozenset(),
}

ALL_STATES: frozenset[str] = frozenset(ALLOWED_TRANSITIONS.keys())


class InvalidTransitionError(ValueError):
    """Raised when a state transition is not permitted."""

    def __init__(self, from_state: str, to_state: str) -> None:
        self.from_state = from_state
        self.to_state = to_state
        super().__init__(
            f"Cannot transition from '{from_state}' to '{to_state}'. "
            f"Allowed targets: {sorted(ALLOWED_TRANSITIONS.get(from_state, set()))}"
        )


class RunNotFoundError(LookupError):
    """Raised when the run cannot be found in the database."""

    def __init__(self, org_id: str, run_id: str) -> None:
        super().__init__(f"Run '{run_id}' not found for org '{org_id}'.")


# ---------------------------------------------------------------------------
# State machine
# ---------------------------------------------------------------------------


class RunStateMachine:
    """Validates and persists run state transitions.

    Parameters
    ----------
    session:
        Active SQLAlchemy async session.  The caller is responsible for
        committing/rolling back the enclosing transaction.
    org_id:
        Verified organization identifier for multi-tenant scoping.
    run_id:
        Pipeline run identifier (not the ORM primary key).
    """

    def __init__(
        self,
        session: AsyncSession,
        *,
        org_id: str,
        run_id: str,
    ) -> None:
        self._repo = RunRepository(session)
        self._org_id = org_id
        self._run_id = run_id

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    async def transition(
        self,
        to_state: str,
        *,
        error_message: Optional[str] = None,
    ) -> EvalRun:
        """Attempt to move the run to ``to_state``.

        Returns the updated ``EvalRun`` on success.
        Raises ``InvalidTransitionError`` if the transition is not allowed.
        Raises ``RunNotFoundError`` if the run does not exist.
        """
        run = await self._repo.get_by_run_id(self._org_id, self._run_id)
        if run is None:
            raise RunNotFoundError(self._org_id, self._run_id)

        self._validate(run.status, to_state)

        run.status = to_state
        if to_state == "COMPLETE":
            run.completed_at = datetime.now(timezone.utc)
        if error_message is not None or to_state == "FAILED":
            run.error_message = error_message

        await self._repo.session.flush()
        return run

    async def fail(self, *, error_message: str) -> EvalRun:
        """Convenience method: transition directly to FAILED."""
        return await self.transition("FAILED", error_message=error_message)

    async def current_state(self) -> str:
        """Return the current status string without changing anything."""
        run = await self._repo.get_by_run_id(self._org_id, self._run_id)
        if run is None:
            raise RunNotFoundError(self._org_id, self._run_id)
        return run.status

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _validate(from_state: str, to_state: str) -> None:
        if to_state not in ALL_STATES:
            raise InvalidTransitionError(from_state, to_state)
        allowed = ALLOWED_TRANSITIONS.get(from_state, frozenset())
        if to_state not in allowed:
            raise InvalidTransitionError(from_state, to_state)
