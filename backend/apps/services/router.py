from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel

from backend.apps.services.registry import (
    service_registry,
    ServiceStatus,
    ServiceType,
    Service,
    ServiceConfig,
)
from backend.apps.services.docker_manager import docker_manager
from backend.apps.auth.auth import require_admin


router = APIRouter()


class ServiceResponse(BaseModel):
    name: str
    type: str
    description: str
    status: str
    url: str | None
    error: str | None
    ports: dict[str, int]
    gpu: bool


class ServiceActionResponse(BaseModel):
    name: str
    status: str
    message: str


class CreateServiceRequest(BaseModel):
    name: str
    description: str
    image: str
    ports: dict[str, int] = {}  # host_port: container_port
    volumes: dict[str, str] = {}  # host_path: container_path
    environment: dict[str, str] = {}
    gpu: bool = False
    url: str | None = None


class UpdateServiceRequest(BaseModel):
    description: str | None = None
    image: str | None = None
    ports: dict[str, int] | None = None
    volumes: dict[str, str] | None = None
    environment: dict[str, str] | None = None
    gpu: bool | None = None
    url: str | None = None


@router.get("/")
async def list_services() -> list[ServiceResponse]:
    """List all registered services with their current status."""
    # Refresh statuses first
    await docker_manager.refresh_all_statuses()

    services = service_registry.list_all()
    return [
        ServiceResponse(
            name=s.name,
            type=s.type.value,
            description=s.description,
            status=s.status.value,
            url=s.url,
            error=s.error,
            ports=s.config.ports,
            gpu=s.config.gpu,
        )
        for s in services
    ]


@router.get("/docker/status")
async def docker_status() -> dict:
    """Check if Docker is available."""
    available = await docker_manager.check_docker_available()
    return {"docker_available": available}


@router.get("/{service_name}")
async def get_service(service_name: str) -> ServiceResponse:
    """Get info about a specific service."""
    service = service_registry.get(service_name)
    if not service:
        raise HTTPException(status_code=404, detail=f"Service '{service_name}' not found")

    # Refresh status
    if service.type == ServiceType.DOCKER:
        container_name = service.config.container_name or service.name
        status = await docker_manager.get_container_status(container_name)
        service_registry.update_status(service_name, status)
        service = service_registry.get(service_name)

    return ServiceResponse(
        name=service.name,
        type=service.type.value,
        description=service.description,
        status=service.status.value,
        url=service.url,
        error=service.error,
        ports=service.config.ports,
        gpu=service.config.gpu,
    )


@router.post("/{service_name}/start")
async def start_service(service_name: str) -> ServiceActionResponse:
    """Start a service."""
    service = service_registry.get(service_name)
    if not service:
        raise HTTPException(status_code=404, detail=f"Service '{service_name}' not found")

    if service.type != ServiceType.DOCKER:
        raise HTTPException(status_code=400, detail="Only Docker services can be started")

    # Check Docker is available
    if not await docker_manager.check_docker_available():
        raise HTTPException(status_code=500, detail="Docker is not available")

    success = await docker_manager.start_service(service)
    service = service_registry.get(service_name)

    return ServiceActionResponse(
        name=service_name,
        status=service.status.value,
        message="Service started" if success else f"Failed to start: {service.error}",
    )


@router.post("/{service_name}/stop")
async def stop_service(service_name: str) -> ServiceActionResponse:
    """Stop a service."""
    service = service_registry.get(service_name)
    if not service:
        raise HTTPException(status_code=404, detail=f"Service '{service_name}' not found")

    if service.type != ServiceType.DOCKER:
        raise HTTPException(status_code=400, detail="Only Docker services can be stopped")

    success = await docker_manager.stop_service(service)
    service = service_registry.get(service_name)

    return ServiceActionResponse(
        name=service_name,
        status=service.status.value,
        message="Service stopped" if success else f"Failed to stop: {service.error}",
    )


@router.post("/{service_name}/restart")
async def restart_service(service_name: str) -> ServiceActionResponse:
    """Restart a service."""
    service = service_registry.get(service_name)
    if not service:
        raise HTTPException(status_code=404, detail=f"Service '{service_name}' not found")

    await docker_manager.stop_service(service)
    success = await docker_manager.start_service(service)
    service = service_registry.get(service_name)

    return ServiceActionResponse(
        name=service_name,
        status=service.status.value,
        message="Service restarted" if success else f"Failed to restart: {service.error}",
    )


@router.get("/{service_name}/logs")
async def get_service_logs(service_name: str, lines: int = 100) -> dict:
    """Get logs from a service."""
    service = service_registry.get(service_name)
    if not service:
        raise HTTPException(status_code=404, detail=f"Service '{service_name}' not found")

    logs = await docker_manager.get_logs(service, lines)

    return {"name": service_name, "logs": logs}


# Admin-only endpoints

@router.post("/create")
async def create_service(
    request: CreateServiceRequest,
    user: dict = Depends(require_admin),
) -> ServiceResponse:
    """Create a new Docker service (admin only)."""
    if service_registry.get(request.name):
        raise HTTPException(
            status_code=400,
            detail=f"Service '{request.name}' already exists",
        )

    service = Service(
        name=request.name,
        type=ServiceType.DOCKER,
        description=request.description,
        url=request.url,
        config=ServiceConfig(
            image=request.image,
            container_name=request.name,
            ports=request.ports,
            volumes=request.volumes,
            environment=request.environment,
            gpu=request.gpu,
        ),
    )

    service_registry.register(service)

    return ServiceResponse(
        name=service.name,
        type=service.type.value,
        description=service.description,
        status=service.status.value,
        url=service.url,
        error=service.error,
        ports=service.config.ports,
        gpu=service.config.gpu,
    )


@router.put("/{service_name}")
async def update_service(
    service_name: str,
    request: UpdateServiceRequest,
    user: dict = Depends(require_admin),
) -> ServiceResponse:
    """Update a service configuration (admin only)."""
    service = service_registry.get(service_name)
    if not service:
        raise HTTPException(status_code=404, detail=f"Service '{service_name}' not found")

    # Update fields if provided
    if request.description is not None:
        service.description = request.description
    if request.url is not None:
        service.url = request.url
    if request.image is not None:
        service.config.image = request.image
    if request.ports is not None:
        service.config.ports = request.ports
    if request.volumes is not None:
        service.config.volumes = request.volumes
    if request.environment is not None:
        service.config.environment = request.environment
    if request.gpu is not None:
        service.config.gpu = request.gpu

    return ServiceResponse(
        name=service.name,
        type=service.type.value,
        description=service.description,
        status=service.status.value,
        url=service.url,
        error=service.error,
        ports=service.config.ports,
        gpu=service.config.gpu,
    )


@router.delete("/{service_name}")
async def delete_service(
    service_name: str,
    user: dict = Depends(require_admin),
) -> ServiceActionResponse:
    """Delete a service (admin only). Stops container if running."""
    service = service_registry.get(service_name)
    if not service:
        raise HTTPException(status_code=404, detail=f"Service '{service_name}' not found")

    # Stop and remove container if it's a Docker service
    if service.type == ServiceType.DOCKER:
        await docker_manager.remove_service(service)

    # Remove from registry
    service_registry.remove(service_name)

    return ServiceActionResponse(
        name=service_name,
        status="deleted",
        message="Service deleted",
    )
