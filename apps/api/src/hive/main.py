from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from hive.api.v1.router import api_router
from hive.core.config import settings


def create_application() -> FastAPI:
    application = FastAPI(
        title="Hive API",
        version="0.1.0",
        description="Blackbird device-management platform API",
        docs_url="/docs" if settings.environment != "production" else None,
        redoc_url="/redoc" if settings.environment != "production" else None,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    application.include_router(api_router, prefix="/api/v1")

    # Serve the review UI only from the exact, isolated development service.
    import os
    from pathlib import Path
    from fastapi import HTTPException
    from fastapi.responses import FileResponse
    from fastapi.staticfiles import StaticFiles
    from hive.modules.reservations.service import DEV_SCOPE

    web = Path("/app/pilot-web")
    if all(os.environ.get(k) == v for k, v in DEV_SCOPE.items()) and web.is_dir():
        application.mount("/assets", StaticFiles(directory=web / "assets"), name="pilot-assets")

        @application.get("/{path:path}", include_in_schema=False)
        def pilot_ui(path: str):
            if path.startswith("api/"):
                raise HTTPException(404, "Not found")
            candidate = (web / path).resolve()
            if candidate.is_relative_to(web) and candidate.is_file():
                return FileResponse(candidate)
            return FileResponse(web / "index.html")

    return application


app = create_application()
