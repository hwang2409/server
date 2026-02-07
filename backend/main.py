from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from backend.config import settings
from backend.apps.models.router import router as models_router
from backend.apps.inference.router import router as inference_router
from backend.apps.embeddings.router import router as embeddings_router
from backend.apps.services.router import router as services_router
from backend.apps.scripts.router import router as scripts_router
from backend.apps.auth.router import router as auth_router
from backend.apps.auth.auth import init_admin_user
from backend.apps.apikeys.router import router as apikeys_router
from backend.apps.chat.router import router as chat_router
from backend.apps.tasks.router import router as tasks_router
from backend.apps.tasks.scheduler import task_scheduler
from backend.apps.events.router import router as events_router
from backend.apps.events.event_log import event_log


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    print(f"Starting server on {settings.host}:{settings.port}")
    print(f"Machine ID: {settings.machine_id}")
    init_admin_user()
    await task_scheduler.start()
    event_log.log("server", "info", f"Server started ({settings.machine_id})")
    yield
    # Shutdown
    event_log.log("server", "info", "Server shutting down")
    await task_scheduler.stop()
    print("Shutting down server")


app = FastAPI(
    title="Home Server",
    description="A customizable server for running ML models, services, and scripts",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router, prefix="/api/auth", tags=["auth"])
app.include_router(apikeys_router, prefix="/api/keys", tags=["api-keys"])
app.include_router(services_router, prefix="/api/services", tags=["services"])
app.include_router(scripts_router, prefix="/api/scripts", tags=["scripts"])
app.include_router(models_router, prefix="/api/models", tags=["models"])
app.include_router(inference_router, prefix="/api/inference", tags=["inference"])
app.include_router(embeddings_router, prefix="/api/embeddings", tags=["embeddings"])
app.include_router(chat_router, prefix="/api/chat", tags=["chat"])
app.include_router(tasks_router, prefix="/api/tasks", tags=["tasks"])
app.include_router(events_router, prefix="/api/events", tags=["events"])


@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "machine_id": settings.machine_id,
    }
