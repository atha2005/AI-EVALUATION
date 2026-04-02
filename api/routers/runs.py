"""Run-related endpoints.

Registers routes under /api/v1/runs as well as legacy /api/runs aliases.
All business logic stays in api/main.py; this module only re-exports routes
that api/main.py has already registered via include_router.

Phase 3 new run endpoints will be added here under /api/v1/runs.
"""

from typing import Any

from fastapi import APIRouter


router = APIRouter(tags=["runs"])


# ---------------------------------------------------------------------------
# v1 aliases — api/main.py owns the canonical logic; these delegate to the
# same underlying functions via import so both paths remain reachable.
# ---------------------------------------------------------------------------

def _register(main_app_module):
    """Attach v1 alias routes using the handler functions from api/main.py.

    Called at application startup from api/main.py after the handler
    functions are defined.
    """
    router.add_api_route(
        "/api/v1/runs",
        main_app_module.list_runs,
        methods=["GET"],
        response_model=None,
    )
    router.add_api_route(
        "/api/v1/runs/{run_id}",
        main_app_module.get_run_status,
        methods=["GET"],
        response_model=None,
    )
    router.add_api_route(
        "/api/v1/runs/{run_id}/report",
        main_app_module.get_run_report,
        methods=["GET"],
        response_model=None,
    )
    router.add_api_route(
        "/api/v1/evaluate",
        main_app_module.queue_evaluation,
        methods=["POST"],
        response_model=None,
    )
