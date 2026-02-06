# Home Server

A customizable home server platform for running ML models, Docker services, and custom Python scripts. Designed to run on any machine with per-machine configuration.

## Quick Start

### Backend

```bash
pip install -r requirements.txt
uvicorn backend.main:app --reload --port 8001
```

### Frontend

```bash
cd frontend
npm install
npm run dev
```

- Frontend Dashboard: http://localhost:5173
- Backend API: http://localhost:8001
- API Docs (Swagger): http://localhost:8001/docs

**Default admin login**: `admin` / `admin` (change this after first login!)

## Project Structure

```
server/
├── backend/
│   ├── main.py              # FastAPI application
│   ├── config.py            # Settings & config loading
│   └── apps/
│       ├── auth/            # Authentication
│       ├── services/        # Docker service management
│       ├── scripts/         # Custom Python scripts
│       ├── models/          # Model registry & management
│       ├── inference/       # Run inference on models
│       └── embeddings/      # Vector embedding generation
├── scripts/                 # Custom Python scripts (auto-loaded)
│   ├── embeddings.py        # Vector operations
│   ├── text.py              # Text utilities
│   └── math_utils.py        # Math functions
├── data/                    # Runtime data (auto-created)
│   ├── users.json           # User accounts
│   └── sessions.json        # Active sessions
├── frontend/                # React dashboard
├── config.yaml              # Machine-specific config
├── docker-compose.yml
└── Dockerfile
```

## Features

### 1. Authentication

Admin authentication protects sensitive operations like creating/editing scripts and services.

**Default credentials**: `admin` / `admin`

Change password via the API:
```bash
curl -X POST http://localhost:8001/api/auth/change-password \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"current_password": "admin", "new_password": "your-new-password"}'
```

**Protected operations** (require admin login):
- Create, edit, delete scripts
- Create, update, delete services

**Public operations** (no login required):
- View dashboard
- Start/stop services
- Execute script endpoints
- View models

### 2. Docker Service Management

Manage Docker containers directly from the dashboard. Pre-configured services:

| Service | Description | Port |
|---------|-------------|------|
| ollama | Local LLM inference | 11434 |
| vllm | High-performance LLM serving | 8100 |
| jupyter | Jupyter notebooks | 8888 |
| postgres | PostgreSQL database | 5432 |
| minio | S3-compatible object storage | 9000/9001 |
| portainer | Docker management UI | 9443 |

**Add services via dashboard** (requires admin login):
1. Click "Login" and authenticate
2. Click "+ Add Service"
3. Fill in Docker image, ports, etc.

**Or add in code** (`backend/apps/services/registry.py`):
```python
service_registry.register(Service(
    name="redis",
    type=ServiceType.DOCKER,
    description="Redis cache",
    url=None,
    config=ServiceConfig(
        image="redis:alpine",
        container_name="redis",
        ports={"6379": 6379},
    ),
))
```

### 3. Custom Scripts

Write Python scripts that automatically become API endpoints.

**Create via dashboard** (requires admin login):
1. Click "Login" and authenticate
2. Click "+ Add Script"
3. Write your Python code with `@endpoint` decorators

**Or create a file** in `scripts/`:

```python
# scripts/my_script.py
"""My custom utilities."""

from backend.apps.scripts.loader import endpoint

@endpoint("/hello", method="POST", description="Say hello")
def hello(name: str) -> str:
    return f"Hello, {name}!"

@endpoint("/add", method="POST", description="Add two numbers")
def add(a: float, b: float) -> float:
    return a + b
```

**Call it via API**:

```bash
curl -X POST http://localhost:8001/api/scripts/my_script/hello \
  -H "Content-Type: application/json" \
  -d '{"name": "World"}'
# {"result": "Hello, World!"}
```

**Included scripts**:

- `embeddings.py` - cosine similarity, euclidean distance, dot product, normalize, batch cosine
- `text.py` - tokenize, word count, hash, chunk text
- `math_utils.py` - statistics, softmax, sigmoid, relu

**Reload scripts** without restarting:
```bash
curl -X POST http://localhost:8001/api/scripts/reload
```

### 4. Model Registry

Register and manage ML models that can be loaded/unloaded on demand.

```python
from backend.apps.models.registry import model_registry

model_registry.register("my-model", "embedding")
```

## Configuration

Edit `config.yaml` to customize for each machine:

```yaml
machine_id: "my-server"
port: 8000
max_concurrent_inference: 2
max_model_memory_gb: 4.0
models_dir: "./data/models"
```

Override with environment variables (prefix `SERVER_`):

```bash
SERVER_MACHINE_ID=gpu-server SERVER_PORT=9000 uvicorn backend.main:app
```

## API Reference

### Auth
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/auth/login` | POST | Login, returns token |
| `/api/auth/logout` | POST | Logout (requires auth) |
| `/api/auth/me` | GET | Get current user (requires auth) |
| `/api/auth/check` | GET | Check if authenticated |
| `/api/auth/change-password` | POST | Change password (requires auth) |

### Services
| Endpoint | Method | Auth | Description |
|----------|--------|------|-------------|
| `/api/services/` | GET | No | List all services |
| `/api/services/create` | POST | Admin | Create a service |
| `/api/services/{name}` | GET | No | Get service info |
| `/api/services/{name}` | PUT | Admin | Update service |
| `/api/services/{name}` | DELETE | Admin | Delete service |
| `/api/services/{name}/start` | POST | No | Start a service |
| `/api/services/{name}/stop` | POST | No | Stop a service |
| `/api/services/{name}/restart` | POST | No | Restart a service |
| `/api/services/{name}/logs` | GET | No | Get service logs |
| `/api/services/docker/status` | GET | No | Check Docker availability |

### Scripts
| Endpoint | Method | Auth | Description |
|----------|--------|------|-------------|
| `/api/scripts/` | GET | No | List all scripts |
| `/api/scripts/create` | POST | Admin | Create a script |
| `/api/scripts/content/{name}` | GET | Admin | Get script source |
| `/api/scripts/content/{name}` | PUT | Admin | Update script |
| `/api/scripts/{name}` | DELETE | Admin | Delete script |
| `/api/scripts/endpoints` | GET | No | List all endpoints |
| `/api/scripts/reload` | POST | No | Reload all scripts |
| `/api/scripts/{script}/{path}` | POST | No | Execute script endpoint |

### Models
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/models/` | GET | List all models |
| `/api/models/{name}` | GET | Get model info |
| `/api/models/{name}/load` | POST | Load model |
| `/api/models/{name}/unload` | POST | Unload model |

### Inference
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/inference/run` | POST | Run inference |
| `/api/inference/batch` | POST | Batch inference |

### Embeddings
| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/embeddings/generate` | POST | Generate embeddings |
| `/api/embeddings/models` | GET | List embedding models |

## Docker Deployment

```bash
docker compose up --build
```

Or run individual services:

```bash
docker compose up postgres minio -d
```

## Security Notes

- Change the default admin password immediately after first login
- User data is stored in `data/users.json` (add to `.gitignore` if not already)
- Sessions expire after 24 hours
- For production, consider using a proper database and HTTPS
