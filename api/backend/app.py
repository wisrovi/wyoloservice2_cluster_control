"""Main FastAPI application for wyoloservice2_cluster_control."""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend import __version__
from backend.auth import seed_default_admin
from backend.routers.auth_router import router as auth_router
from backend.routers.invokers_router import router as invokers_router
from backend.routers.overview_router import router as overview_router
from backend.routers.tasks_router import router as tasks_router

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan context manager that seeds admin user in Redis on startup.

    Args:
        app: FastAPI application instance.

    Yields:
        None: Yields execution back to the FastAPI runtime.
    """
    print("=== [STARTUP] Starting NeuralForge Cluster Admin API ===")
    seed_default_admin()
    yield
    print("=== [SHUTDOWN] Stopping NeuralForge Cluster Admin API ===")

app = FastAPI(
    title="NeuralForge Cluster Admin API",
    description="Centralized Cluster Administration, Storage Volumes, FinOps and Node Governance API",
    version=__version__,
    lifespan=lifespan,
)

# CORS configuration to allow local Streamlit and remote dashboards
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(auth_router)
app.include_router(invokers_router)
app.include_router(tasks_router)
app.include_router(overview_router)

@app.get("/")
async def root():
    """Retrieve API root service information and documentation links.

    Returns:
        dict: Basic service identification, version, operational status, and swagger docs URL.
    """
    return {
        "service": "wyoloservice2_cluster_control",
        "version": __version__,
        "status": "operational",
        "docs": "/docs",
    }

@app.get("/health")
async def health():
    """Verify application health and availability.

    Returns:
        dict: Status payload with confirmation string.
    """
    return {"status": "ok"}
