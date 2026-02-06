"""API Key storage with simple encryption."""

import json
import os
import base64
from pathlib import Path
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC


DATA_DIR = Path(__file__).parent.parent.parent.parent / "data"
KEYS_FILE = DATA_DIR / "api_keys.enc"
SALT_FILE = DATA_DIR / ".api_keys_salt"

# Fixed set of supported API keys
API_KEY_DEFINITIONS = [
    {"id": "openai", "name": "OpenAI", "env_var": "OPENAI_API_KEY", "placeholder": "sk-..."},
    {"id": "anthropic", "name": "Anthropic (Claude)", "env_var": "ANTHROPIC_API_KEY", "placeholder": "sk-ant-..."},
    {"id": "google", "name": "Google AI (Gemini)", "env_var": "GOOGLE_API_KEY", "placeholder": "AI..."},
    {"id": "huggingface", "name": "Hugging Face", "env_var": "HF_API_KEY", "placeholder": "hf_..."},
    {"id": "replicate", "name": "Replicate", "env_var": "REPLICATE_API_TOKEN", "placeholder": "r8_..."},
    {"id": "stability", "name": "Stability AI", "env_var": "STABILITY_API_KEY", "placeholder": "sk-..."},
    {"id": "mistral", "name": "Mistral AI", "env_var": "MISTRAL_API_KEY", "placeholder": ""},
    {"id": "groq", "name": "Groq", "env_var": "GROQ_API_KEY", "placeholder": "gsk_..."},
    {"id": "together", "name": "Together AI", "env_var": "TOGETHER_API_KEY", "placeholder": ""},
    {"id": "cohere", "name": "Cohere", "env_var": "COHERE_API_KEY", "placeholder": ""},
    {"id": "elevenlabs", "name": "ElevenLabs", "env_var": "ELEVENLABS_API_KEY", "placeholder": ""},
    {"id": "github", "name": "GitHub", "env_var": "GITHUB_TOKEN", "placeholder": "ghp_..."},
]


class APIKeyStore:
    """Encrypted storage for API keys."""

    def __init__(self):
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        self._fernet = self._get_fernet()
        self._keys: dict[str, str] = {}
        self._load()

    def _get_fernet(self) -> Fernet:
        """Get or create encryption key based on machine-specific secret."""
        secret = os.environ.get("API_KEYS_SECRET", "default-dev-secret-change-in-prod")

        if SALT_FILE.exists():
            salt = SALT_FILE.read_bytes()
        else:
            salt = os.urandom(16)
            SALT_FILE.write_bytes(salt)

        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
        )
        key = base64.urlsafe_b64encode(kdf.derive(secret.encode()))
        return Fernet(key)

    def _load(self):
        """Load keys from encrypted file."""
        if KEYS_FILE.exists():
            try:
                encrypted = KEYS_FILE.read_bytes()
                decrypted = self._fernet.decrypt(encrypted)
                self._keys = json.loads(decrypted.decode())
            except Exception:
                self._keys = {}
        else:
            self._keys = {}

    def _save(self):
        """Save keys to encrypted file."""
        data = json.dumps(self._keys).encode()
        encrypted = self._fernet.encrypt(data)
        KEYS_FILE.write_bytes(encrypted)

    def _mask_key(self, key: str) -> str:
        """Mask an API key for display."""
        if len(key) <= 8:
            return "*" * len(key)
        return key[:4] + "*" * (len(key) - 8) + key[-4:]

    def set(self, key_id: str, value: str):
        """Store an API key."""
        # Validate key_id
        definition = next((d for d in API_KEY_DEFINITIONS if d["id"] == key_id), None)
        if not definition:
            raise ValueError(f"Unknown API key: {key_id}")

        if value:
            self._keys[key_id] = value
            os.environ[definition["env_var"]] = value
        else:
            # Empty value means delete
            self._keys.pop(key_id, None)
            os.environ.pop(definition["env_var"], None)

        self._save()

    def get(self, key_id: str) -> str | None:
        """Get an API key value."""
        return self._keys.get(key_id)

    def get_all(self) -> list[dict]:
        """Get all API key definitions with their current state."""
        result = []
        for definition in API_KEY_DEFINITIONS:
            key_id = definition["id"]
            value = self._keys.get(key_id, "")
            result.append({
                "id": key_id,
                "name": definition["name"],
                "env_var": definition["env_var"],
                "placeholder": definition["placeholder"],
                "is_set": bool(value),
                "masked": self._mask_key(value) if value else "",
            })
        return result

    def set_all(self, keys: dict[str, str]):
        """Set multiple API keys at once."""
        for key_id, value in keys.items():
            definition = next((d for d in API_KEY_DEFINITIONS if d["id"] == key_id), None)
            if not definition:
                continue

            if value:
                self._keys[key_id] = value
                os.environ[definition["env_var"]] = value
            else:
                self._keys.pop(key_id, None)
                os.environ.pop(definition["env_var"], None)

        self._save()

    def load_to_env(self):
        """Load all keys into environment variables."""
        for definition in API_KEY_DEFINITIONS:
            key_id = definition["id"]
            value = self._keys.get(key_id)
            if value:
                os.environ[definition["env_var"]] = value


# Singleton instance
api_key_store = APIKeyStore()
api_key_store.load_to_env()
