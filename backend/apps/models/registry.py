from dataclasses import dataclass, field
from typing import Any


@dataclass
class ModelEntry:
    name: str
    type: str
    loaded: bool = False
    memory_mb: float | None = None
    instance: Any = None
    config: dict = field(default_factory=dict)


class ModelRegistry:
    """Registry for managing ML models."""

    def __init__(self):
        self._models: dict[str, ModelEntry] = {}

    def register(self, name: str, model_type: str, config: dict | None = None):
        """Register a model that can be loaded."""
        self._models[name] = ModelEntry(
            name=name,
            type=model_type,
            config=config or {},
        )

    def list_models(self) -> list[dict]:
        """List all registered models."""
        return [
            {
                "name": m.name,
                "type": m.type,
                "loaded": m.loaded,
                "memory_mb": m.memory_mb,
            }
            for m in self._models.values()
        ]

    def get_model(self, name: str) -> dict | None:
        """Get model info by name."""
        if name not in self._models:
            return None
        m = self._models[name]
        return {
            "name": m.name,
            "type": m.type,
            "loaded": m.loaded,
            "memory_mb": m.memory_mb,
        }

    def get_instance(self, name: str) -> Any:
        """Get the loaded model instance."""
        if name not in self._models:
            return None
        return self._models[name].instance

    async def load_model(self, name: str, config: dict | None = None) -> bool:
        """Load a model into memory."""
        if name not in self._models:
            return False

        entry = self._models[name]
        if entry.loaded:
            return True

        # TODO: Implement actual model loading based on type
        # This is where you'd load from disk, download, etc.
        entry.loaded = True
        entry.config.update(config or {})

        return True

    async def unload_model(self, name: str) -> bool:
        """Unload a model from memory."""
        if name not in self._models:
            return False

        entry = self._models[name]
        if not entry.loaded:
            return True

        # TODO: Cleanup model resources
        entry.instance = None
        entry.loaded = False
        entry.memory_mb = None

        return True


# Global registry instance
model_registry = ModelRegistry()
