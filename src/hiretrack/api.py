import httpx
from fastapi import FastAPI
from sqlalchemy.orm import sessionmaker

from hiretrack.config import Settings, get_settings
from hiretrack.db import make_engine
from hiretrack.job_posts import HashingEmbedder, OllamaEmbedder, OllamaParser, RulesParser
from hiretrack.routes import applications, companies, cv_versions, insights, job_posts


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    app = FastAPI(title="hiretrack", version="0.1.0")
    app.dependency_overrides[get_settings] = lambda: settings
    app.state.session_factory = sessionmaker(
        make_engine(settings.database_url), expire_on_commit=False
    )
    if settings.llm_backend == "ollama":
        ollama = httpx.Client(base_url=settings.ollama_url)
        app.state.job_post_parser = OllamaParser(ollama, settings.ollama_model)
        app.state.embedder = OllamaEmbedder(ollama, settings.ollama_embed_model)
    else:
        app.state.job_post_parser = RulesParser()
        app.state.embedder = HashingEmbedder()
    app.include_router(companies.router)
    app.include_router(cv_versions.router)
    app.include_router(applications.router)
    app.include_router(insights.router)
    app.include_router(job_posts.router)

    @app.get("/health", tags=["ops"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app
