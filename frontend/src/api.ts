const API_BASE = "http://localhost:8001";

// Token storage
let authToken: string | null = localStorage.getItem("authToken");

export function setAuthToken(token: string | null) {
  authToken = token;
  if (token) {
    localStorage.setItem("authToken", token);
  } else {
    localStorage.removeItem("authToken");
  }
}

export function getAuthToken(): string | null {
  return authToken;
}

function authHeaders(): HeadersInit {
  const headers: HeadersInit = { "Content-Type": "application/json" };
  if (authToken) {
    headers["Authorization"] = `Bearer ${authToken}`;
  }
  return headers;
}

// Types
export interface ModelInfo {
  name: string;
  type: string;
  loaded: boolean;
  memory_mb: number | null;
}

export interface HealthStatus {
  status: string;
  machine_id: string;
}

export interface ServiceInfo {
  name: string;
  type: string;
  description: string;
  status: "stopped" | "starting" | "running" | "stopping" | "error" | "unknown";
  url: string | null;
  error: string | null;
  ports: Record<string, number>;
  gpu: boolean;
}

export interface DockerStatus {
  docker_available: boolean;
}

export interface ScriptParameter {
  name: string;
  type: string;
  required: boolean;
  default?: unknown;
}

export interface ScriptEndpoint {
  name: string;
  path: string;
  method: string;
  description: string;
  parameters?: ScriptParameter[];
}

export interface ScriptInfo {
  name: string;
  description: string;
  endpoints: ScriptEndpoint[];
  error: string | null;
}

export interface User {
  username: string;
  role: string;
}

export interface AuthCheck {
  authenticated: boolean;
  username?: string;
  role?: string;
}

// Auth
export async function login(username: string, password: string): Promise<User> {
  const res = await fetch(`${API_BASE}/api/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ username, password }),
  });
  if (!res.ok) {
    const data = await res.json();
    throw new Error(data.detail || "Login failed");
  }
  const data = await res.json();
  setAuthToken(data.token);
  return { username: data.username, role: data.role };
}

export async function logout(): Promise<void> {
  try {
    await fetch(`${API_BASE}/api/auth/logout`, {
      method: "POST",
      headers: authHeaders(),
    });
  } finally {
    setAuthToken(null);
  }
}

export async function checkAuth(): Promise<AuthCheck> {
  const res = await fetch(`${API_BASE}/api/auth/check`, {
    headers: authHeaders(),
  });
  if (!res.ok) {
    setAuthToken(null);
    return { authenticated: false };
  }
  return res.json();
}

export async function changePassword(currentPassword: string, newPassword: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/auth/change-password`, {
    method: "POST",
    headers: authHeaders(),
    body: JSON.stringify({ current_password: currentPassword, new_password: newPassword }),
  });
  if (!res.ok) {
    const data = await res.json();
    throw new Error(data.detail || "Failed to change password");
  }
}

// Health
export async function fetchHealth(): Promise<HealthStatus> {
  const res = await fetch(`${API_BASE}/health`);
  if (!res.ok) throw new Error("Failed to fetch health");
  return res.json();
}

// Models
export async function fetchModels(): Promise<ModelInfo[]> {
  const res = await fetch(`${API_BASE}/api/models/`);
  if (!res.ok) throw new Error("Failed to fetch models");
  return res.json();
}

export async function loadModel(name: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/models/${name}/load`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name }),
  });
  if (!res.ok) throw new Error(`Failed to load model ${name}`);
}

export async function unloadModel(name: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/models/${name}/unload`, {
    method: "POST",
  });
  if (!res.ok) throw new Error(`Failed to unload model ${name}`);
}

// Services
export async function fetchServices(): Promise<ServiceInfo[]> {
  const res = await fetch(`${API_BASE}/api/services/`);
  if (!res.ok) throw new Error("Failed to fetch services");
  return res.json();
}

export async function fetchDockerStatus(): Promise<DockerStatus> {
  const res = await fetch(`${API_BASE}/api/services/docker/status`);
  if (!res.ok) throw new Error("Failed to fetch Docker status");
  return res.json();
}

export async function startService(name: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/services/${name}/start`, {
    method: "POST",
  });
  if (!res.ok) {
    const data = await res.json();
    throw new Error(data.detail || `Failed to start ${name}`);
  }
}

export async function stopService(name: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/services/${name}/stop`, {
    method: "POST",
  });
  if (!res.ok) {
    const data = await res.json();
    throw new Error(data.detail || `Failed to stop ${name}`);
  }
}

export async function restartService(name: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/services/${name}/restart`, {
    method: "POST",
  });
  if (!res.ok) {
    const data = await res.json();
    throw new Error(data.detail || `Failed to restart ${name}`);
  }
}

export async function createService(service: {
  name: string;
  description: string;
  image: string;
  ports?: Record<string, number>;
  volumes?: Record<string, string>;
  environment?: Record<string, string>;
  gpu?: boolean;
  url?: string;
}): Promise<ServiceInfo> {
  const res = await fetch(`${API_BASE}/api/services/create`, {
    method: "POST",
    headers: authHeaders(),
    body: JSON.stringify(service),
  });
  if (!res.ok) {
    const data = await res.json();
    throw new Error(data.detail || "Failed to create service");
  }
  return res.json();
}

export async function deleteService(name: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/services/${name}`, {
    method: "DELETE",
    headers: authHeaders(),
  });
  if (!res.ok) {
    const data = await res.json();
    throw new Error(data.detail || "Failed to delete service");
  }
}

// Scripts
export async function fetchScripts(): Promise<ScriptInfo[]> {
  const res = await fetch(`${API_BASE}/api/scripts/`);
  if (!res.ok) throw new Error("Failed to fetch scripts");
  return res.json();
}

export async function reloadScripts(): Promise<void> {
  const res = await fetch(`${API_BASE}/api/scripts/reload`, {
    method: "POST",
  });
  if (!res.ok) throw new Error("Failed to reload scripts");
}

export async function createScript(name: string, content: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/scripts/create`, {
    method: "POST",
    headers: authHeaders(),
    body: JSON.stringify({ name, content }),
  });
  if (!res.ok) {
    const data = await res.json();
    throw new Error(data.detail || "Failed to create script");
  }
}

export async function getScriptContent(name: string): Promise<string> {
  const res = await fetch(`${API_BASE}/api/scripts/content/${name}`, {
    headers: authHeaders(),
  });
  if (!res.ok) {
    const data = await res.json();
    throw new Error(data.detail || "Failed to get script content");
  }
  const data = await res.json();
  return data.content;
}

export async function updateScript(name: string, content: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/scripts/content/${name}`, {
    method: "PUT",
    headers: authHeaders(),
    body: JSON.stringify({ content }),
  });
  if (!res.ok) {
    const data = await res.json();
    throw new Error(data.detail || "Failed to update script");
  }
}

export async function deleteScript(name: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/scripts/${name}`, {
    method: "DELETE",
    headers: authHeaders(),
  });
  if (!res.ok) {
    const data = await res.json();
    throw new Error(data.detail || "Failed to delete script");
  }
}

export async function callScript(
  scriptName: string,
  endpoint: string,
  params: Record<string, unknown>
): Promise<unknown> {
  const res = await fetch(`${API_BASE}/api/scripts/${scriptName}${endpoint}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(params),
  });
  if (!res.ok) {
    const data = await res.json();
    throw new Error(data.detail || "Script execution failed");
  }
  const data = await res.json();
  return data.result;
}

// Scheduled Tasks
export interface ScheduledTask {
  id: string;
  name: string;
  cron: string;
  script_name: string;
  endpoint_path: string;
  params: Record<string, unknown>;
  enabled: boolean;
  created_at: string;
  last_run: string | null;
  next_run: string | null;
  last_status: "success" | "error" | null;
  last_error: string | null;
}

export interface TaskRunRecord {
  started_at: string;
  finished_at: string;
  status: "success" | "error";
  result: string | null;
  error: string | null;
}

export async function fetchTasks(): Promise<ScheduledTask[]> {
  const res = await fetch(`${API_BASE}/api/tasks/`);
  if (!res.ok) throw new Error("Failed to fetch tasks");
  return res.json();
}

export async function createTask(task: {
  name: string;
  cron: string;
  script_name: string;
  endpoint_path: string;
  params?: Record<string, unknown>;
  enabled?: boolean;
}): Promise<ScheduledTask> {
  const res = await fetch(`${API_BASE}/api/tasks/`, {
    method: "POST",
    headers: authHeaders(),
    body: JSON.stringify(task),
  });
  if (!res.ok) {
    const data = await res.json();
    throw new Error(data.detail || "Failed to create task");
  }
  return res.json();
}

export async function updateTask(id: string, updates: Partial<ScheduledTask>): Promise<ScheduledTask> {
  const res = await fetch(`${API_BASE}/api/tasks/${id}`, {
    method: "PUT",
    headers: authHeaders(),
    body: JSON.stringify(updates),
  });
  if (!res.ok) {
    const data = await res.json();
    throw new Error(data.detail || "Failed to update task");
  }
  return res.json();
}

export async function deleteTask(id: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/tasks/${id}`, {
    method: "DELETE",
    headers: authHeaders(),
  });
  if (!res.ok) {
    const data = await res.json();
    throw new Error(data.detail || "Failed to delete task");
  }
}

export async function runTaskNow(id: string): Promise<TaskRunRecord> {
  const res = await fetch(`${API_BASE}/api/tasks/${id}/run`, {
    method: "POST",
    headers: authHeaders(),
  });
  if (!res.ok) {
    const data = await res.json();
    throw new Error(data.detail || "Failed to run task");
  }
  return res.json();
}

export async function fetchTaskHistory(id: string): Promise<TaskRunRecord[]> {
  const res = await fetch(`${API_BASE}/api/tasks/${id}/history`);
  if (!res.ok) throw new Error("Failed to fetch task history");
  return res.json();
}

// Events
export interface EventInfo {
  id: string;
  timestamp: string;
  type: "script" | "task" | "service" | "server" | "auth";
  level: "info" | "success" | "error" | "warning";
  summary: string;
  detail?: Record<string, unknown>;
  duration_ms?: number;
}

export interface EventsResponse {
  events: EventInfo[];
  total: number;
}

export async function fetchEvents(
  type?: string,
  limit = 100,
  offset = 0
): Promise<EventsResponse> {
  const params = new URLSearchParams();
  if (type) params.set("type", type);
  params.set("limit", String(limit));
  params.set("offset", String(offset));
  const res = await fetch(`${API_BASE}/api/events/?${params}`);
  if (!res.ok) throw new Error("Failed to fetch events");
  return res.json();
}

export async function clearEvents(): Promise<void> {
  const res = await fetch(`${API_BASE}/api/events/`, {
    method: "DELETE",
    headers: authHeaders(),
  });
  if (!res.ok) {
    const data = await res.json();
    throw new Error(data.detail || "Failed to clear events");
  }
}

// API Keys
export interface APIKeyInfo {
  id: string;
  name: string;
  env_var: string;
  placeholder: string;
  is_set: boolean;
  masked: string;
}

export async function fetchAPIKeys(): Promise<APIKeyInfo[]> {
  const res = await fetch(`${API_BASE}/api/keys/`, {
    headers: authHeaders(),
  });
  if (!res.ok) throw new Error("Failed to fetch API keys");
  return res.json();
}

export async function updateAPIKeys(keys: Record<string, string>): Promise<void> {
  const res = await fetch(`${API_BASE}/api/keys/`, {
    method: "PUT",
    headers: authHeaders(),
    body: JSON.stringify({ keys }),
  });
  if (!res.ok) {
    const data = await res.json();
    throw new Error(data.detail || "Failed to update API keys");
  }
}
