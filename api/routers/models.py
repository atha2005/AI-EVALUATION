"""Model/provider-related endpoints.

Registers routes under /api/v1/models as well as legacy /api/ aliases.
"""

from fastapi import APIRouter


router = APIRouter(tags=["models"])


def _register(main_app_module):
    """Attach v1 alias routes using handler functions from api/main.py."""
    router.add_api_route(
        "/api/v1/validate-key",
        main_app_module.validate_key,
        methods=["POST"],
        response_model=None,
    )
    router.add_api_route(
        "/api/v1/leaderboard",
        main_app_module.get_leaderboard,
        methods=["GET"],
        response_model=None,
    )
    router.add_api_route(
        "/api/v1/status",
        main_app_module.get_status,
        methods=["GET"],
        response_model=None,
    )
