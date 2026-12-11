from fastapi import FastAPI
from sqlalchemy.orm import sessionmaker

from hiretrack.config import Settings, get_settings
from hiretrack.db import make_engine
from hiretrack.routes import applications, companies, cv_versions, insights


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(title="hiretrack", version="0.1.0")
    app.dependency_overrides[get_settings] = lambda: settings
    app.state.session_factory = sessionmaker(
        make_engine(settings.database_url), expire_on_commit=False
    )
    app.include_router(companies.router)
    app.include_router(cv_versions.router)
    app.include_router(applications.router)
    app.include_router(insights.router)

    @app.get("/health", tags=["ops"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app
