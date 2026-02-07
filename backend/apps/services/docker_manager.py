import asyncio
import subprocess
import json
from typing import Any

from backend.apps.services.registry import (
    Service,
    ServiceStatus,
    ServiceType,
    service_registry,
)


class DockerManager:
    """Manage Docker containers for services."""

    async def _run_docker(self, *args: str) -> tuple[int, str, str]:
        """Run a docker command and return (returncode, stdout, stderr)."""
        proc = await asyncio.create_subprocess_exec(
            "docker", *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await proc.communicate()
        return proc.returncode, stdout.decode(), stderr.decode()

    async def check_docker_available(self) -> bool:
        """Check if Docker is available."""
        code, _, _ = await self._run_docker("version")
        return code == 0

    async def get_container_status(self, container_name: str) -> ServiceStatus:
        """Get the status of a container by name."""
        code, stdout, _ = await self._run_docker(
            "inspect", "-f", "{{.State.Status}}", container_name
        )
        if code != 0:
            return ServiceStatus.STOPPED

        status = stdout.strip()
        status_map = {
            "running": ServiceStatus.RUNNING,
            "created": ServiceStatus.STOPPED,
            "restarting": ServiceStatus.STARTING,
            "paused": ServiceStatus.STOPPED,
            "exited": ServiceStatus.STOPPED,
            "dead": ServiceStatus.ERROR,
        }
        return status_map.get(status, ServiceStatus.UNKNOWN)

    async def start_service(self, service: Service) -> bool:
        """Start a service container."""
        if service.type != ServiceType.DOCKER:
            return False

        config = service.config
        container_name = config.container_name or service.name

        # Check if container already exists
        existing_status = await self.get_container_status(container_name)

        if existing_status == ServiceStatus.RUNNING:
            return True

        if existing_status != ServiceStatus.STOPPED or existing_status == ServiceStatus.UNKNOWN:
            # Container exists but stopped, start it
            code, _, stderr = await self._run_docker("start", container_name)
            if code == 0:
                service_registry.update_status(service.name, ServiceStatus.RUNNING)
                return True
            # If start failed, container might not exist, try to create it

        # Build docker run command
        args = ["run", "-d", "--name", container_name]

        # Add port mappings
        for host_port, container_port in config.ports.items():
            args.extend(["-p", f"{host_port}:{container_port}"])

        # Add volume mappings
        for host_path, container_path in config.volumes.items():
            args.extend(["-v", f"{host_path}:{container_path}"])

        # Add environment variables
        for key, value in config.environment.items():
            args.extend(["-e", f"{key}={value}"])

        # Add GPU support
        if config.gpu:
            args.extend(["--gpus", "all"])

        # Add restart policy
        args.extend(["--restart", "unless-stopped"])

        # Add image
        args.append(config.image)

        # Special handling for certain images
        if "minio" in config.image:
            args.extend(["server", "/data", "--console-address", ":9001"])

        service_registry.update_status(service.name, ServiceStatus.STARTING)
        code, stdout, stderr = await self._run_docker(*args)

        from backend.apps.events.event_log import event_log

        if code == 0:
            container_id = stdout.strip()[:12]
            service_registry.set_container_id(service.name, container_id)
            service_registry.update_status(service.name, ServiceStatus.RUNNING)
            event_log.log("service", "success", f"Service '{service.name}' started", detail={"service": service.name, "action": "start"})
            return True
        else:
            service_registry.update_status(service.name, ServiceStatus.ERROR, stderr)
            event_log.log("service", "error", f"Service '{service.name}' failed to start", detail={"service": service.name, "action": "start", "error": stderr.strip()})
            return False

    async def stop_service(self, service: Service) -> bool:
        """Stop a service container."""
        if service.type != ServiceType.DOCKER:
            return False

        container_name = service.config.container_name or service.name

        service_registry.update_status(service.name, ServiceStatus.STOPPING)
        code, _, stderr = await self._run_docker("stop", container_name)

        from backend.apps.events.event_log import event_log

        if code == 0:
            service_registry.update_status(service.name, ServiceStatus.STOPPED)
            event_log.log("service", "success", f"Service '{service.name}' stopped", detail={"service": service.name, "action": "stop"})
            return True
        else:
            service_registry.update_status(service.name, ServiceStatus.ERROR, stderr)
            event_log.log("service", "error", f"Service '{service.name}' failed to stop", detail={"service": service.name, "action": "stop", "error": stderr.strip()})
            return False

    async def remove_service(self, service: Service) -> bool:
        """Remove a service container."""
        if service.type != ServiceType.DOCKER:
            return False

        container_name = service.config.container_name or service.name

        # Stop first if running
        await self.stop_service(service)

        code, _, _ = await self._run_docker("rm", container_name)
        return code == 0

    async def get_logs(self, service: Service, lines: int = 100) -> str:
        """Get logs from a service container."""
        if service.type != ServiceType.DOCKER:
            return ""

        container_name = service.config.container_name or service.name
        code, stdout, stderr = await self._run_docker(
            "logs", "--tail", str(lines), container_name
        )

        if code != 0:
            return f"Error getting logs: {stderr}"

        return stdout + stderr

    async def refresh_all_statuses(self):
        """Refresh the status of all Docker services."""
        for service in service_registry.list_all():
            if service.type == ServiceType.DOCKER:
                container_name = service.config.container_name or service.name
                status = await self.get_container_status(container_name)
                service_registry.update_status(service.name, status)


# Global instance
docker_manager = DockerManager()
