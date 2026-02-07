import { useEffect, useState } from "react";
import { CodeEditor } from "./CodeEditor";
import {
  fetchHealth,
  fetchModels,
  fetchServices,
  fetchDockerStatus,
  fetchScripts,
  reloadScripts,
  loadModel,
  unloadModel,
  startService,
  stopService,
  createService,
  deleteService,
  createScript,
  getScriptContent,
  updateScript,
  deleteScript,
  login,
  logout,
  checkAuth,
  type HealthStatus,
  type ModelInfo,
  type ServiceInfo,
  type ScriptInfo,
  type ScriptEndpoint,
  type User,
  type APIKeyInfo,
  fetchAPIKeys,
  updateAPIKeys,
  type ScheduledTask,
  type TaskRunRecord,
  fetchTasks,
  createTask,
  updateTask,
  deleteTask,
  runTaskNow,
  fetchTaskHistory,
  type EventInfo,
  fetchEvents,
  clearEvents,
} from "./api";
import { ChatDrawer } from "./ChatDrawer";
import { useToast, Toasts } from "./Toast";
import "./App.css";

function App() {
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [models, setModels] = useState<ModelInfo[]>([]);
  const [services, setServices] = useState<ServiceInfo[]>([]);
  const [scripts, setScripts] = useState<ScriptInfo[]>([]);
  const [dockerAvailable, setDockerAvailable] = useState(false);
  const [loading, setLoading] = useState(true);
  const { toasts, toast, dismiss } = useToast();
  const [actionInProgress, setActionInProgress] = useState<string | null>(null);
  const [expandedScripts, setExpandedScripts] = useState<Set<string>>(new Set());

  // Auth state
  const [user, setUser] = useState<User | null>(null);
  const [showLogin, setShowLogin] = useState(false);
  const [loginUsername, setLoginUsername] = useState("");
  const [loginPassword, setLoginPassword] = useState("");
  const [loginError, setLoginError] = useState("");

  // Admin modals
  const [showCreateService, setShowCreateService] = useState(false);
  const [showCreateScript, setShowCreateScript] = useState(false);
  const [showEditScript, setShowEditScript] = useState<string | null>(null);
  const [editScriptContent, setEditScriptContent] = useState("");
  const [showAPIKeys, setShowAPIKeys] = useState(false);

  // API Keys
  const [apiKeys, setApiKeys] = useState<APIKeyInfo[]>([]);
  const [apiKeyValues, setApiKeyValues] = useState<Record<string, string>>({});

  // Form state for creating service
  const [newService, setNewService] = useState({
    name: "",
    description: "",
    image: "",
    ports: "",
    gpu: false,
    url: "",
  });

  // Form state for creating script
  const [newScript, setNewScript] = useState({ name: "", content: "" });

  // Tasks state
  const [tasks, setTasks] = useState<ScheduledTask[]>([]);
  const [showCreateTask, setShowCreateTask] = useState(false);
  const [expandedTasks, setExpandedTasks] = useState<Set<string>>(new Set());
  const [taskHistory, setTaskHistory] = useState<Record<string, TaskRunRecord[]>>({});
  const [newTask, setNewTask] = useState({
    name: "",
    cron: "",
    script_name: "",
    endpoint_path: "",
  });

  // Events state
  const [events, setEvents] = useState<EventInfo[]>([]);
  const [eventsTotal, setEventsTotal] = useState(0);
  const [eventFilter, setEventFilter] = useState<string | undefined>(undefined);

  const isAdmin = user?.role === "admin";

  const refresh = async () => {
    try {
      const [healthData, modelsData, servicesData, dockerData, scriptsData, tasksData, eventsData] = await Promise.all([
        fetchHealth(),
        fetchModels(),
        fetchServices(),
        fetchDockerStatus(),
        fetchScripts(),
        fetchTasks(),
        fetchEvents(eventFilter),
      ]);
      setHealth(healthData);
      setModels(modelsData);
      setServices(servicesData);
      setDockerAvailable(dockerData.docker_available);
      setScripts(scriptsData);
      setTasks(tasksData);
      setEvents(eventsData.events);
      setEventsTotal(eventsData.total);
    } catch {
      // silent — avoid spamming toasts on polling failures
    } finally {
      setLoading(false);
    }
  };

  const loadAPIKeys = async () => {
    try {
      const keys = await fetchAPIKeys();
      setApiKeys(keys);
    } catch {
      // Silently fail if not authenticated
    }
  };

  useEffect(() => {
    // Check if already logged in
    checkAuth().then((auth) => {
      if (auth.authenticated && auth.username && auth.role) {
        setUser({ username: auth.username, role: auth.role });
        loadAPIKeys();
      }
    });

    refresh();
    const interval = setInterval(refresh, 5000);
    return () => clearInterval(interval);
  }, []);

  useEffect(() => {
    fetchEvents(eventFilter).then((data) => {
      setEvents(data.events);
      setEventsTotal(data.total);
    }).catch(() => {});
  }, [eventFilter]);

  const handleClearEvents = async () => {
    try {
      await clearEvents();
      toast("Events cleared", "success");
      setEvents([]);
      setEventsTotal(0);
    } catch (e) {
      toast(e instanceof Error ? e.message : "Failed to clear events", "error");
    }
  };

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoginError("");
    try {
      const u = await login(loginUsername, loginPassword);
      setUser(u);
      setShowLogin(false);
      setLoginUsername("");
      setLoginPassword("");
      loadAPIKeys();
    } catch (e) {
      setLoginError(e instanceof Error ? e.message : "Login failed");
    }
  };

  const handleLogout = async () => {
    await logout();
    setUser(null);
  };

  const handleLoad = async (name: string) => {
    try {
      await loadModel(name);
      toast(`Model ${name} loaded`, "success");
      refresh();
    } catch (e) {
      toast(e instanceof Error ? e.message : "Failed to load model", "error");
    }
  };

  const handleUnload = async (name: string) => {
    try {
      await unloadModel(name);
      toast(`Model ${name} unloaded`, "success");
      refresh();
    } catch (e) {
      toast(e instanceof Error ? e.message : "Failed to unload model", "error");
    }
  };

  const handleServiceAction = async (name: string, action: "start" | "stop") => {
    setActionInProgress(name);
    try {
      if (action === "start") {
        await startService(name);
      } else {
        await stopService(name);
      }
      toast(`Service ${name} ${action === "start" ? "started" : "stopped"}`, "success");
      await refresh();
    } catch (e) {
      toast(e instanceof Error ? e.message : `Failed to ${action} service`, "error");
    } finally {
      setActionInProgress(null);
    }
  };

  const handleCreateService = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const ports: Record<string, number> = {};
      if (newService.ports) {
        newService.ports.split(",").forEach((p) => {
          const [host, container] = p.trim().split(":");
          if (host && container) {
            ports[host] = parseInt(container);
          }
        });
      }
      await createService({
        name: newService.name,
        description: newService.description,
        image: newService.image,
        ports,
        gpu: newService.gpu,
        url: newService.url || undefined,
      });
      setShowCreateService(false);
      setNewService({ name: "", description: "", image: "", ports: "", gpu: false, url: "" });
      toast(`Service ${newService.name} created`, "success");
      refresh();
    } catch (e) {
      toast(e instanceof Error ? e.message : "Failed to create service", "error");
    }
  };

  const handleDeleteService = async (name: string) => {
    if (!confirm(`Delete service "${name}"?`)) return;
    try {
      await deleteService(name);
      toast(`Service ${name} deleted`, "success");
      refresh();
    } catch (e) {
      toast(e instanceof Error ? e.message : "Failed to delete service", "error");
    }
  };

  const handleReloadScripts = async () => {
    try {
      await reloadScripts();
      toast("Scripts reloaded", "success");
      await refresh();
    } catch (e) {
      toast(e instanceof Error ? e.message : "Failed to reload scripts", "error");
    }
  };

  const handleCreateScript = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await createScript(newScript.name, newScript.content);
      setShowCreateScript(false);
      toast(`Script ${newScript.name} created`, "success");
      setNewScript({ name: "", content: "" });
      refresh();
    } catch (e) {
      toast(e instanceof Error ? e.message : "Failed to create script", "error");
    }
  };

  const handleEditScript = async (name: string) => {
    try {
      const content = await getScriptContent(name);
      setEditScriptContent(content);
      setShowEditScript(name);
    } catch (e) {
      toast(e instanceof Error ? e.message : "Failed to load script", "error");
    }
  };

  const handleSaveScript = async () => {
    if (!showEditScript) return;
    try {
      await updateScript(showEditScript, editScriptContent);
      toast(`Script ${showEditScript} saved`, "success");
      setShowEditScript(null);
      refresh();
    } catch (e) {
      toast(e instanceof Error ? e.message : "Failed to save script", "error");
    }
  };

  const handleDeleteScript = async (name: string) => {
    if (!confirm(`Delete script "${name}.py"?`)) return;
    try {
      await deleteScript(name);
      toast(`Script ${name} deleted`, "success");
      refresh();
    } catch (e) {
      toast(e instanceof Error ? e.message : "Failed to delete script", "error");
    }
  };

  const handleOpenAPIKeys = () => {
    // Initialize form with empty values (we don't show existing values for security)
    setApiKeyValues({});
    setShowAPIKeys(true);
  };

  const handleSaveAPIKeys = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      // Only send non-empty values
      const keysToUpdate: Record<string, string> = {};
      for (const [id, value] of Object.entries(apiKeyValues)) {
        if (value.trim()) {
          keysToUpdate[id] = value.trim();
        }
      }
      if (Object.keys(keysToUpdate).length > 0) {
        await updateAPIKeys(keysToUpdate);
        loadAPIKeys();
      }
      setShowAPIKeys(false);
      setApiKeyValues({});
      toast("API keys saved", "success");
    } catch (e) {
      toast(e instanceof Error ? e.message : "Failed to save API keys", "error");
    }
  };

  const handleClearAPIKey = async (keyId: string) => {
    try {
      await updateAPIKeys({ [keyId]: "" });
      toast("API key cleared", "success");
      loadAPIKeys();
    } catch (e) {
      toast(e instanceof Error ? e.message : "Failed to clear API key", "error");
    }
  };

  // Task handlers
  const handleCreateTask = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await createTask(newTask);
      setShowCreateTask(false);
      setNewTask({ name: "", cron: "", script_name: "", endpoint_path: "" });
      toast("Task created", "success");
      refresh();
    } catch (e) {
      toast(e instanceof Error ? e.message : "Failed to create task", "error");
    }
  };

  const handleToggleTask = async (id: string, enabled: boolean) => {
    try {
      await updateTask(id, { enabled });
      toast(`Task ${enabled ? "enabled" : "disabled"}`, "success");
      refresh();
    } catch (e) {
      toast(e instanceof Error ? e.message : "Failed to update task", "error");
    }
  };

  const handleDeleteTask = async (id: string) => {
    if (!confirm("Delete this scheduled task?")) return;
    try {
      await deleteTask(id);
      toast("Task deleted", "success");
      refresh();
    } catch (e) {
      toast(e instanceof Error ? e.message : "Failed to delete task", "error");
    }
  };

  const handleRunTask = async (id: string) => {
    try {
      const result = await runTaskNow(id);
      toast(result.status === "success" ? "Task ran successfully" : `Task failed: ${result.error}`, result.status === "success" ? "success" : "error");
      refresh();
    } catch (e) {
      toast(e instanceof Error ? e.message : "Failed to run task", "error");
    }
  };

  const toggleTask = async (id: string) => {
    setExpandedTasks((prev) => {
      const next = new Set(prev);
      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
        fetchTaskHistory(id).then((h) => setTaskHistory((prev) => ({ ...prev, [id]: h }))).catch(() => {});
      }
      return next;
    });
  };

  const getEndpointsForScript = (scriptName: string) => {
    const script = scripts.find((s) => s.name === scriptName);
    return script?.endpoints || [];
  };

  const toggleScript = (name: string) => {
    setExpandedScripts((prev) => {
      const next = new Set(prev);
      if (next.has(name)) {
        next.delete(name);
      } else {
        next.add(name);
      }
      return next;
    });
  };

  const getStatusColor = (status: ServiceInfo["status"]) => {
    switch (status) {
      case "running":
        return "running";
      case "starting":
      case "stopping":
        return "pending";
      case "error":
        return "error";
      default:
        return "stopped";
    }
  };

  const copyEndpoint = (scriptName: string, path: string) => {
    const url = `http://localhost:8001/api/scripts/${scriptName}${path}`;
    navigator.clipboard.writeText(url);
  };

  const generatePythonCode = (scriptName: string, ep: ScriptEndpoint): string => {
    const url = `http://localhost:8001/api/scripts/${scriptName}${ep.path}`;
    const params = ep.parameters || [];

    const cleanType = (t: string) => t.replace(/<class '(.+)'>/g, "$1");

    const getDefaultValue = (type: string): string => {
      const t = cleanType(type).toLowerCase();
      if (t.includes("list[float]") || t.includes("list[int]")) return "[1.0, 2.0, 3.0]";
      if (t.includes("list[str]")) return '["a", "b", "c"]';
      if (t.includes("list")) return "[]";
      if (t.includes("float")) return "1.0";
      if (t.includes("int")) return "1";
      if (t.includes("str")) return '"example"';
      if (t.includes("bool")) return "True";
      if (t.includes("dict")) return "{}";
      return "None";
    };

    // Generate input variables section
    const inputVars = params.map(p =>
      `${p.name} = ${getDefaultValue(p.type)}  # ${cleanType(p.type)}${p.required ? "" : " (optional)"}`
    ).join("\n");

    const inputSection = params.length > 0
      ? `# Input variables - modify these values\n${inputVars}\n\n`
      : "";

    // Generate data dict using variable names
    const dataLines = params.map(p => `        "${p.name}": ${p.name},`).join("\n");
    const dataBlock = params.length > 0
      ? `data = {\n${dataLines}\n    }\n    `
      : "";

    const requestArgs = params.length > 0 ? "url, json=data" : "url";

    return `import requests

${inputSection}def ${ep.name}(${params.map(p => p.name).join(", ")}):
    url = "${url}"
    ${dataBlock}response = requests.${ep.method.toLowerCase()}(${requestArgs})
    response.raise_for_status()
    return response.json()

result = ${ep.name}(${params.map(p => p.name).join(", ")})
print(result)
`;
  };

  const copyPythonCode = (scriptName: string, ep: ScriptEndpoint) => {
    const code = generatePythonCode(scriptName, ep);
    navigator.clipboard.writeText(code);
  };

  return (
    <div className="container">
      <header>
        <h1>Home Server</h1>
        <div className="header-actions">
          {user ? (
            <div className="user-info">
              <span className="username">{user.username}</span>
              <span className="role-badge">{user.role}</span>
              <button onClick={handleLogout} className="logout-btn">Logout</button>
            </div>
          ) : (
            <button onClick={() => setShowLogin(true)} className="login-btn">Login</button>
          )}
          <button onClick={refresh} className="refresh-btn">Refresh</button>
        </div>
      </header>

      {/* Login Modal */}
      {showLogin && (
        <div className="modal-overlay" onClick={() => setShowLogin(false)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <h3>Login</h3>
            <form onSubmit={handleLogin}>
              {loginError && <div className="form-error">{loginError}</div>}
              <input
                type="text"
                placeholder="Username"
                value={loginUsername}
                onChange={(e) => setLoginUsername(e.target.value)}
                autoFocus
              />
              <input
                type="password"
                placeholder="Password"
                value={loginPassword}
                onChange={(e) => setLoginPassword(e.target.value)}
              />
              <div className="modal-actions">
                <button type="button" onClick={() => setShowLogin(false)}>Cancel</button>
                <button type="submit" className="primary">Login</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Create Service Modal */}
      {showCreateService && (
        <div className="modal-overlay" onClick={() => setShowCreateService(false)}>
          <div className="modal wide" onClick={(e) => e.stopPropagation()}>
            <h3>Create Service</h3>
            <form onSubmit={handleCreateService}>
              <input
                type="text"
                placeholder="Name (e.g., redis)"
                value={newService.name}
                onChange={(e) => setNewService({ ...newService, name: e.target.value })}
                required
              />
              <input
                type="text"
                placeholder="Description"
                value={newService.description}
                onChange={(e) => setNewService({ ...newService, description: e.target.value })}
                required
              />
              <input
                type="text"
                placeholder="Docker image (e.g., redis:alpine)"
                value={newService.image}
                onChange={(e) => setNewService({ ...newService, image: e.target.value })}
                required
              />
              <input
                type="text"
                placeholder="Ports (e.g., 6379:6379, 8080:80)"
                value={newService.ports}
                onChange={(e) => setNewService({ ...newService, ports: e.target.value })}
              />
              <input
                type="text"
                placeholder="URL (optional, e.g., http://localhost:8080)"
                value={newService.url}
                onChange={(e) => setNewService({ ...newService, url: e.target.value })}
              />
              <label className="checkbox-label">
                <input
                  type="checkbox"
                  checked={newService.gpu}
                  onChange={(e) => setNewService({ ...newService, gpu: e.target.checked })}
                />
                Requires GPU
              </label>
              <div className="modal-actions">
                <button type="button" onClick={() => setShowCreateService(false)}>Cancel</button>
                <button type="submit" className="primary">Create</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Create Script Modal */}
      {showCreateScript && (
        <div className="modal-overlay" onClick={() => setShowCreateScript(false)}>
          <div className="modal wide" onClick={(e) => e.stopPropagation()}>
            <h3>Create Script</h3>
            <form onSubmit={handleCreateScript}>
              <div className="file-upload-area">
                <input
                  type="file"
                  accept=".py"
                  id="script-file-input"
                  onChange={(e) => {
                    const file = e.target.files?.[0];
                    if (file) {
                      const reader = new FileReader();
                      reader.onload = (event) => {
                        const content = event.target?.result as string;
                        const name = file.name.replace(/\.py$/, "");
                        setNewScript({ name, content });
                      };
                      reader.readAsText(file);
                    }
                  }}
                />
                <label htmlFor="script-file-input" className="file-upload-label">
                  <span className="file-upload-icon">📄</span>
                  <span>Drop a .py file here or click to browse</span>
                </label>
              </div>
              <div className="form-divider">
                <span>or enter manually</span>
              </div>
              <input
                type="text"
                placeholder="Script name (e.g., my_utils)"
                value={newScript.name}
                onChange={(e) => setNewScript({ ...newScript, name: e.target.value })}
                required
              />
              <textarea
                placeholder={`"""My custom script."""

from backend.apps.scripts.loader import endpoint

@endpoint("/hello", method="POST", description="Say hello")
def hello(name: str) -> str:
    return f"Hello, {name}!"`}
                value={newScript.content}
                onChange={(e) => setNewScript({ ...newScript, content: e.target.value })}
                rows={15}
                required
              />
              <div className="modal-actions">
                <button type="button" onClick={() => setShowCreateScript(false)}>Cancel</button>
                <button type="submit" className="primary">Create</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Edit Script Modal */}
      {showEditScript && (
        <div className="modal-overlay" onClick={() => setShowEditScript(null)}>
          <div className="modal editor-modal" onClick={(e) => e.stopPropagation()}>
            <CodeEditor
              value={editScriptContent}
              onChange={setEditScriptContent}
              filename={`${showEditScript}.py`}
            />
            <div className="modal-actions">
              <button type="button" onClick={() => setShowEditScript(null)}>Cancel</button>
              <button type="button" className="primary" onClick={handleSaveScript}>Save</button>
            </div>
          </div>
        </div>
      )}

      {/* Create Task Modal */}
      {showCreateTask && (
        <div className="modal-overlay" onClick={() => setShowCreateTask(false)}>
          <div className="modal wide" onClick={(e) => e.stopPropagation()}>
            <h3>Create Scheduled Task</h3>
            <form onSubmit={handleCreateTask}>
              <input
                type="text"
                placeholder="Task name (e.g., Hourly stats refresh)"
                value={newTask.name}
                onChange={(e) => setNewTask({ ...newTask, name: e.target.value })}
                required
              />
              <input
                type="text"
                placeholder="Cron expression (e.g., */5 * * * *)"
                value={newTask.cron}
                onChange={(e) => setNewTask({ ...newTask, cron: e.target.value })}
                required
              />
              <select
                value={newTask.script_name}
                onChange={(e) => setNewTask({ ...newTask, script_name: e.target.value, endpoint_path: "" })}
                required
              >
                <option value="">Select script...</option>
                {scripts.filter((s) => !s.error && s.endpoints.length > 0).map((s) => (
                  <option key={s.name} value={s.name}>{s.name}</option>
                ))}
              </select>
              <select
                value={newTask.endpoint_path}
                onChange={(e) => setNewTask({ ...newTask, endpoint_path: e.target.value })}
                required
                disabled={!newTask.script_name}
              >
                <option value="">Select endpoint...</option>
                {getEndpointsForScript(newTask.script_name).map((ep) => (
                  <option key={ep.path} value={ep.path}>{ep.path} — {ep.description}</option>
                ))}
              </select>
              <div className="modal-actions">
                <button type="button" onClick={() => setShowCreateTask(false)}>Cancel</button>
                <button type="submit" className="primary">Create</button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Edit API Keys Modal */}
      {showAPIKeys && (
        <div className="modal-overlay" onClick={() => setShowAPIKeys(false)}>
          <div className="modal wide" onClick={(e) => e.stopPropagation()}>
            <h3>Edit API Keys</h3>
            <p className="modal-hint">Enter new values for keys you want to update. Leave blank to keep existing values.</p>
            <form onSubmit={handleSaveAPIKeys}>
              <div className="apikeys-form">
                {apiKeys.map((key) => (
                  <div key={key.id} className="apikey-field">
                    <label htmlFor={`apikey-${key.id}`}>
                      <span className="apikey-field-name">{key.name}</span>
                      <span className="apikey-field-env">{key.env_var}</span>
                    </label>
                    <input
                      id={`apikey-${key.id}`}
                      type="password"
                      placeholder={key.is_set ? "••••••••" : key.placeholder || "Enter API key"}
                      value={apiKeyValues[key.id] || ""}
                      onChange={(e) => setApiKeyValues({ ...apiKeyValues, [key.id]: e.target.value })}
                    />
                  </div>
                ))}
              </div>
              <div className="modal-actions">
                <button type="button" onClick={() => setShowAPIKeys(false)}>Cancel</button>
                <button type="submit" className="primary">Save Changes</button>
              </div>
            </form>
          </div>
        </div>
      )}

      <div className="status-bar">
        {loading ? (
          <span className="status-item"><span className="status-dot offline" />connecting</span>
        ) : health ? (
          <>
            <span className="status-item"><span className="status-dot online" />{health.machine_id}</span>
            <span className="status-item"><span className={`status-dot ${dockerAvailable ? "online" : "offline"}`} />docker</span>
          </>
        ) : (
          <span className="status-item"><span className="status-dot offline" />offline</span>
        )}
      </div>

      <section className="services-section">
        <div className="section-header">
          <h2>Services</h2>
          {isAdmin && (
            <button onClick={() => setShowCreateService(true)} className="add-btn">
              + Add Service
            </button>
          )}
        </div>
        {!dockerAvailable ? (
          <p className="empty-state">Docker is not available. Start Docker to manage services.</p>
        ) : (
          <div className="services-grid">
            {services.map((service) => (
              <div key={service.name} className={`service-card ${getStatusColor(service.status)}`}>
                <div className="service-header">
                  <span className="service-name">{service.name}</span>
                  <span className={`service-status ${getStatusColor(service.status)}`}>
                    {service.status}
                  </span>
                </div>
                <p className="service-description">{service.description}</p>
                <div className="service-meta">
                  {service.gpu && <span className="service-tag gpu">GPU</span>}
                  {Object.keys(service.ports).map((port) => (
                    <span key={port} className="service-tag port">:{port}</span>
                  ))}
                </div>
                {service.error && <p className="service-error">{service.error}</p>}
                <div className="service-actions">
                  {service.status === "running" ? (
                    <>
                      {service.url && (
                        <a href={service.url} target="_blank" rel="noopener noreferrer" className="btn-open">
                          Open
                        </a>
                      )}
                      <button
                        onClick={() => handleServiceAction(service.name, "stop")}
                        disabled={actionInProgress === service.name}
                        className="btn-stop"
                      >
                        {actionInProgress === service.name ? "..." : "Stop"}
                      </button>
                    </>
                  ) : (
                    <button
                      onClick={() => handleServiceAction(service.name, "start")}
                      disabled={actionInProgress === service.name || service.status === "starting"}
                      className="btn-start"
                    >
                      {actionInProgress === service.name || service.status === "starting" ? "Starting..." : "Start"}
                    </button>
                  )}
                  {isAdmin && service.status !== "running" && (
                    <button onClick={() => handleDeleteService(service.name)} className="btn-delete">
                      Delete
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="scripts-section">
        <div className="section-header">
          <h2>Scripts</h2>
          <div className="section-actions">
            {isAdmin && (
              <button onClick={() => setShowCreateScript(true)} className="add-btn">
                + Add Script
              </button>
            )}
            <button onClick={handleReloadScripts} className="reload-btn">
              Reload
            </button>
          </div>
        </div>
        {scripts.length === 0 ? (
          <p className="empty-state">No scripts found. Add Python files to the scripts/ folder.</p>
        ) : (
          <div className="scripts-list">
            {scripts.map((script) => (
              <div key={script.name} className={`script-card ${script.error ? "error" : ""}`}>
                <div className="script-header" onClick={() => toggleScript(script.name)}>
                  <div className="script-info">
                    <span className="script-name">{script.name}.py</span>
                    <span className="script-description">{script.description}</span>
                  </div>
                  <div className="script-meta">
                    {isAdmin && (
                      <button
                        className="edit-btn"
                        onClick={(e) => { e.stopPropagation(); handleEditScript(script.name); }}
                      >
                        Edit
                      </button>
                    )}
                    {isAdmin && (
                      <button
                        className="delete-btn"
                        onClick={(e) => { e.stopPropagation(); handleDeleteScript(script.name); }}
                      >
                        Delete
                      </button>
                    )}
                    <span className="endpoint-count">
                      {script.endpoints.length} endpoint{script.endpoints.length !== 1 ? "s" : ""}
                    </span>
                    <span className={`expand-icon ${expandedScripts.has(script.name) ? "expanded" : ""}`}>
                      ▶
                    </span>
                  </div>
                </div>
                {script.error && <p className="script-error">{script.error}</p>}
                {expandedScripts.has(script.name) && script.endpoints.length > 0 && (
                  <div className="endpoints-list">
                    {script.endpoints.map((ep) => (
                      <div key={ep.path} className="endpoint-item">
                        <div className="endpoint-main">
                          <span className={`endpoint-method ${ep.method.toLowerCase()}`}>{ep.method}</span>
                          <code className="endpoint-path">/api/scripts/{script.name}{ep.path}</code>
                          <button className="copy-btn" onClick={() => copyEndpoint(script.name, ep.path)} title="Copy URL">
                            URL
                          </button>
                          <button className="copy-btn copy-python" onClick={() => copyPythonCode(script.name, ep)} title="Copy Python code">
                            Python
                          </button>
                        </div>
                        <p className="endpoint-description">{ep.description}</p>
                        {ep.parameters && ep.parameters.length > 0 && (
                          <div className="endpoint-params">
                            {ep.parameters.map((param) => (
                              <span key={param.name} className="param">
                                <span className="param-name">{param.name}</span>
                                <span className="param-type">
                                  {param.type.replace(/<class '(.+)'>/g, "$1")}
                                </span>
                                {!param.required && <span className="param-optional">optional</span>}
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </section>

      {isAdmin && (
        <section className="tasks-section">
          <div className="section-header">
            <h2>Scheduled Tasks</h2>
            <button onClick={() => setShowCreateTask(true)} className="add-btn">
              + Add Task
            </button>
          </div>
          {tasks.length === 0 ? (
            <p className="empty-state">No scheduled tasks. Create one to automate script endpoints.</p>
          ) : (
            <div className="tasks-list">
              {tasks.map((task) => (
                <div key={task.id} className={`task-card ${!task.enabled ? "disabled" : ""}`}>
                  <div className="task-header" onClick={() => toggleTask(task.id)}>
                    <div className="task-info">
                      <span className="task-name">{task.name}</span>
                      <span className="task-target">{task.script_name}{task.endpoint_path}</span>
                    </div>
                    <div className="task-meta">
                      <span className="task-cron">{task.cron}</span>
                      <button
                        className={`task-enabled ${task.enabled ? "on" : "off"}`}
                        onClick={(e) => { e.stopPropagation(); handleToggleTask(task.id, !task.enabled); }}
                      >
                        {task.enabled ? "ON" : "OFF"}
                      </button>
                      <button
                        className="run-btn"
                        onClick={(e) => { e.stopPropagation(); handleRunTask(task.id); }}
                      >
                        Run
                      </button>
                      <button
                        className="delete-btn"
                        onClick={(e) => { e.stopPropagation(); handleDeleteTask(task.id); }}
                      >
                        Delete
                      </button>
                      <span className={`expand-icon ${expandedTasks.has(task.id) ? "expanded" : ""}`}>
                        ▶
                      </span>
                    </div>
                  </div>
                  {task.last_error && <p className="task-error">{task.last_error}</p>}
                  {expandedTasks.has(task.id) && (
                    <div className="task-details">
                      <div className="task-times">
                        {task.next_run && <span className="task-time">Next: {new Date(task.next_run).toLocaleString()}</span>}
                        {task.last_run && (
                          <span className="task-time">
                            Last: {new Date(task.last_run).toLocaleString()}
                            {task.last_status && (
                              <span className={`task-last-status ${task.last_status}`}>{task.last_status}</span>
                            )}
                          </span>
                        )}
                      </div>
                      {taskHistory[task.id] && taskHistory[task.id].length > 0 && (
                        <div className="task-history">
                          <span className="task-history-title">History</span>
                          {taskHistory[task.id].map((run, i) => (
                            <div key={i} className={`history-item ${run.status}`}>
                              <span className="history-time">{new Date(run.started_at).toLocaleString()}</span>
                              <span className={`history-status ${run.status}`}>{run.status}</span>
                              {run.error && <span className="history-error">{run.error}</span>}
                              {run.result && <span className="history-result">{run.result}</span>}
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </section>
      )}

      <section className="events-section">
        <div className="section-header">
          <h2>Event Log</h2>
          <div className="section-actions">
            {isAdmin && (
              <button onClick={handleClearEvents} className="delete-btn">Clear</button>
            )}
          </div>
        </div>
        <div className="event-filters">
          {[undefined, "script", "task", "service", "server", "auth"].map((t) => (
            <button
              key={t ?? "all"}
              className={`event-filter-btn ${eventFilter === t ? "active" : ""}`}
              onClick={() => setEventFilter(t)}
            >
              {t ?? "All"}
            </button>
          ))}
        </div>
        {events.length === 0 ? (
          <p className="empty-state">No events recorded yet.</p>
        ) : (
          <>
            <div className="events-list">
              {events.map((evt) => (
                <div key={evt.id} className={`event-item level-${evt.level}`}>
                  <span className={`event-type-badge type-${evt.type}`}>{evt.type}</span>
                  <span className="event-time">{new Date(evt.timestamp).toLocaleString()}</span>
                  <span className="event-summary">{evt.summary}</span>
                  {evt.duration_ms != null && (
                    <span className="event-duration">{evt.duration_ms}ms</span>
                  )}
                </div>
              ))}
            </div>
            {events.length < eventsTotal && (
              <div className="events-footer">Showing {events.length} of {eventsTotal} events</div>
            )}
          </>
        )}
      </section>

      {isAdmin && (
        <section className="apikeys-section">
          <div className="section-header">
            <h2>API Keys</h2>
            <button onClick={handleOpenAPIKeys} className="add-btn">
              Edit Keys
            </button>
          </div>
          <div className="apikeys-grid">
            {apiKeys.map((key) => (
              <div key={key.id} className={`apikey-card ${key.is_set ? "set" : "unset"}`}>
                <div className="apikey-info">
                  <span className="apikey-name">{key.name}</span>
                  <code className="apikey-env">{key.env_var}</code>
                </div>
                <div className="apikey-status">
                  {key.is_set ? (
                    <>
                      <code className="apikey-masked">{key.masked}</code>
                      <button onClick={() => handleClearAPIKey(key.id)} className="btn-clear" title="Clear key">
                        ×
                      </button>
                    </>
                  ) : (
                    <span className="apikey-notset">Not set</span>
                  )}
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      <section className="models-section">
        <h2>Models</h2>
        {models.length === 0 ? (
          <p className="empty-state">No models registered. Add models to the registry to see them here.</p>
        ) : (
          <div className="models-grid">
            {models.map((model) => (
              <div key={model.name} className="model-card">
                <div className="model-header">
                  <span className="model-name">{model.name}</span>
                  <span className={`model-status ${model.loaded ? "loaded" : "unloaded"}`}>
                    {model.loaded ? "Loaded" : "Not loaded"}
                  </span>
                </div>
                <p className="model-type">{model.type}</p>
                {model.memory_mb && <p className="model-memory">{model.memory_mb.toFixed(1)} MB</p>}
                <button
                  onClick={() => (model.loaded ? handleUnload(model.name) : handleLoad(model.name))}
                  className={model.loaded ? "btn-unload" : "btn-load"}
                >
                  {model.loaded ? "Unload" : "Load"}
                </button>
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="endpoints-section">
        <h2>API</h2>
        <p>
          <a href="http://localhost:8001/docs" target="_blank" rel="noopener">
            View API documentation (Swagger)
          </a>
        </p>
      </section>
      {isAdmin && <ChatDrawer onScriptsChanged={refresh} />}
      <Toasts toasts={toasts} dismiss={dismiss} />
    </div>
  );
}

export default App;
