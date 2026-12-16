from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api import auth, health, orgs, projects
from app.core.config import settings
from app.db.session import check_rls_is_enforced


@asynccontextmanager
async def lifespan(app: FastAPI):
    check_rls_is_enforced()
    yield


app = FastAPI(title=settings.app_name, version="0.4.0", lifespan=lifespan)
app.include_router(health.router)
app.include_router(auth.router)
app.include_router(orgs.router)
app.include_router(projects.router)


@app.get("/")
def root() -> dict:
    return {"name": settings.app_name, "docs": "/docs"}
