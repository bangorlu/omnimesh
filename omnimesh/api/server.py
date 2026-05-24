"""FastAPI server for OmniMesh platform."""

from __future__ import annotations

import time
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from omnimesh.api.routes import router


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.start_time = time.time()
    yield


def create_app(title: str = "OmniMesh API", version: str = "1.0.0", debug: bool = False) -> FastAPI:
    app = FastAPI(
        title=title,
        description="Decentralized AI compute network API",
        version=version,
        lifespan=lifespan,
        docs_url="/docs" if debug else None,
    )
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])
    app.include_router(router, prefix="/api/v1")

    @app.get("/health")
    async def health():
        return {"status": "healthy", "version": version}

    return app
