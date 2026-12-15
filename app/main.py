from fastapi import FastAPI

from app.api import auth, health
from app.core.config import settings

app = FastAPI(title=settings.app_name, version="0.2.0")
app.include_router(health.router)
app.include_router(auth.router)


@app.get("/")
def root() -> dict:
    return {"name": settings.app_name, "docs": "/docs"}
