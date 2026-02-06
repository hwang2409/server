from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class ServiceStatus(str, Enum):
    STOPPED = "stopped"
    STARTING = "starting"
    RUNNING = "running"
    STOPPING = "stopping"
    ERROR = "error"
    UNKNOWN = "unknown"


class ServiceType(str, Enum):
    DOCKER = "docker"
    PROCESS = "process"
    EXTERNAL = "external"  # For services not managed by this server


@dataclass
class ServiceConfig:
    # Docker config
    image: str | None = None
    container_name: str | None = None
    ports: dict[str, int] = field(default_factory=dict)  # host_port: container_port
    volumes: dict[str, str] = field(default_factory=dict)  # host_path: container_path
    environment: dict[str, str] = field(default_factory=dict)
    gpu: bool = False

    # Process config
    command: str | None = None
    working_dir: str | None = None

    # External config
    health_url: str | None = None


@dataclass
class Service:
    name: str
    type: ServiceType
    description: str
    config: ServiceConfig
    status: ServiceStatus = ServiceStatus.STOPPED
    url: str | None = None  # URL to access the service UI
    container_id: str | None = None
    error: str | None = None
    metadata: dict = field(default_factory=dict)


class ServiceRegistry:
    """Registry for managing services."""

    def __init__(self):
        self._services: dict[str, Service] = {}
        self._register_default_services()

    def _register_default_services(self):
        """Register commonly used services."""

        # Ollama - Local LLM inference
        self.register(Service(
            name="ollama",
            type=ServiceType.DOCKER,
            description="Run LLMs locally",
            url="http://localhost:11434",
            config=ServiceConfig(
                image="ollama/ollama:latest",
                container_name="ollama",
                ports={"11434": 11434},
                volumes={"/Users/Shared/ollama": "/root/.ollama"},
                gpu=True,
            ),
        ))

        # vLLM - High performance LLM serving
        self.register(Service(
            name="vllm",
            type=ServiceType.DOCKER,
            description="High-performance LLM inference",
            url="http://localhost:8000",
            config=ServiceConfig(
                image="vllm/vllm-openai:latest",
                container_name="vllm",
                ports={"8100": 8000},
                gpu=True,
            ),
        ))

        # Jupyter - Notebooks
        self.register(Service(
            name="jupyter",
            type=ServiceType.DOCKER,
            description="Jupyter notebooks",
            url="http://localhost:8888",
            config=ServiceConfig(
                image="jupyter/scipy-notebook:latest",
                container_name="jupyter",
                ports={"8888": 8888},
                volumes={"./notebooks": "/home/jovyan/work"},
                environment={"JUPYTER_TOKEN": "server"},
            ),
        ))

        # PostgreSQL - Database
        self.register(Service(
            name="postgres",
            type=ServiceType.DOCKER,
            description="PostgreSQL database",
            url=None,
            config=ServiceConfig(
                image="postgres:16-alpine",
                container_name="postgres",
                ports={"5432": 5432},
                volumes={"./data/postgres": "/var/lib/postgresql/data"},
                environment={
                    "POSTGRES_USER": "server",
                    "POSTGRES_PASSWORD": "server",
                    "POSTGRES_DB": "server",
                },
            ),
        ))

        # MinIO - Object storage
        self.register(Service(
            name="minio",
            type=ServiceType.DOCKER,
            description="S3-compatible object storage",
            url="http://localhost:9001",
            config=ServiceConfig(
                image="minio/minio:latest",
                container_name="minio",
                ports={"9000": 9000, "9001": 9001},
                volumes={"./data/minio": "/data"},
                environment={
                    "MINIO_ROOT_USER": "minioadmin",
                    "MINIO_ROOT_PASSWORD": "minioadmin",
                },
            ),
        ))

        # Portainer - Docker management UI
        self.register(Service(
            name="portainer",
            type=ServiceType.DOCKER,
            description="Docker management UI",
            url="http://localhost:9443",
            config=ServiceConfig(
                image="portainer/portainer-ce:latest",
                container_name="portainer",
                ports={"9443": 9443},
                volumes={
                    "/var/run/docker.sock": "/var/run/docker.sock",
                    "./data/portainer": "/data",
                },
            ),
        ))

    def register(self, service: Service):
        """Register a service."""
        self._services[service.name] = service

    def get(self, name: str) -> Service | None:
        """Get a service by name."""
        return self._services.get(name)

    def list_all(self) -> list[Service]:
        """List all services."""
        return list(self._services.values())

    def update_status(self, name: str, status: ServiceStatus, error: str | None = None):
        """Update a service's status."""
        if name in self._services:
            self._services[name].status = status
            self._services[name].error = error

    def set_container_id(self, name: str, container_id: str | None):
        """Set the container ID for a service."""
        if name in self._services:
            self._services[name].container_id = container_id

    def remove(self, name: str) -> bool:
        """Remove a service from the registry."""
        if name in self._services:
            del self._services[name]
            return True
        return False


# Global registry instance
service_registry = ServiceRegistry()
