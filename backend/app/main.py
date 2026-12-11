"""FastAPI-Anwendung VAMIREO.recruiting."""

from fastapi import APIRouter, Depends, FastAPI, Request, Response
from fastapi.openapi.utils import get_openapi

from app.api import health
from app.api.internal import applications, auth, dashboard, jobs, mail_intake, privacy, stats, work, workflow
from app.api.internal.admin import (
    audit,
    intake_config,
    kerberos,
    ldap,
    mail_intake_config,
    org,
    privacy_config,
    roles,
    settings,
    smtp,
    system,
    users,
    workflow_config,
)
from app.api.public import branding, consent, portal
from app.authn.deps import require_system
from app.authz.principal import Principal
from app.core.config import get_settings
from app.core.errors import install_error_handlers
from app.core.logging import configure_logging
from app.version import PRODUCT_NAME, __version__

INTERNAL_PREFIX = "/api/internal/v1"
PUBLIC_PREFIX = "/api/public/v1"


def create_app() -> FastAPI:
    s = get_settings()
    configure_logging(s.log_level)
    app = FastAPI(title=f"{PRODUCT_NAME} API", version=__version__, docs_url=None, redoc_url=None, openapi_url=None)
    install_error_handlers(app)

    public = APIRouter(prefix=PUBLIC_PREFIX)
    public.include_router(branding.router)
    public.include_router(portal.router)
    public.include_router(consent.router)
    app.include_router(public)

    internal = APIRouter(prefix=INTERNAL_PREFIX)
    for module in (
        auth,
        applications,
        workflow,
        dashboard,
        jobs,
        work,
        users,
        roles,
        org,
        ldap,
        kerberos,
        settings,
        smtp,
        intake_config,
        audit,
        system,
        workflow_config,
        privacy,
        stats,
        privacy_config,
        mail_intake,
        mail_intake_config,
    ):
        internal.include_router(module.router)

    if s.api_docs_enabled:

        @internal.get("/openapi.json", include_in_schema=False)
        def openapi(_: Principal = Depends(require_system("system.api_docs.read"))) -> dict:
            return get_openapi(title=app.title, version=app.version, routes=app.routes)

    app.include_router(internal)
    app.include_router(health.router)

    @app.middleware("http")
    async def security_headers(request: Request, call_next) -> Response:  # noqa: ANN001
        response: Response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "same-origin")
        if request.url.path.startswith("/api/internal"):
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    return app


app = create_app()
