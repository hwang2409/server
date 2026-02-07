import { useState, useRef, useEffect, useCallback } from "react";
import Markdown from "react-markdown";
import { getAuthToken } from "./api";
import "./ChatDrawer.css";

const API_BASE = "http://localhost:8001";
const STORAGE_KEY = "chatMessages";

const MUTATING_TOOLS = new Set([
  "create_script", "edit_script", "delete_script",
  "start_service", "stop_service", "restart_service",
  "create_scheduled_task", "toggle_scheduled_task", "delete_scheduled_task",
]);

interface Message {
  role: "user" | "assistant";
  content: string;
  toolCalls?: ToolCall[];
}

interface ToolCall {
  id: string;
  tool: string;
  status: "running" | "done" | "error";
}

function loadMessages(): Message[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    return raw ? JSON.parse(raw) : [];
  } catch {
    return [];
  }
}

function saveMessages(messages: Message[]) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(messages));
  } catch {}
}

interface ChatDrawerProps {
  onScriptsChanged: () => void;
}

export function ChatDrawer({ onScriptsChanged }: ChatDrawerProps) {
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState<Message[]>(loadMessages);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const bottomRef = useRef<HTMLDivElement>(null);
  const abortRef = useRef<AbortController | null>(null);
  const hadMutatingToolRef = useRef(false);

  const scroll = useCallback(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, []);

  useEffect(scroll, [messages, scroll]);

  useEffect(() => {
    const toSave = messages.filter((m) => m.content || m.toolCalls?.length);
    saveMessages(toSave);
  }, [messages]);

  // Escape to close
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" && open) setOpen(false);
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open]);

  const send = async () => {
    const text = input.trim();
    if (!text || streaming) return;

    const userMsg: Message = { role: "user", content: text };
    const all = [...messages, userMsg];
    setMessages(all);
    setInput("");
    setStreaming(true);
    hadMutatingToolRef.current = false;

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      const res = await fetch(`${API_BASE}/api/chat/`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${getAuthToken()}`,
        },
        body: JSON.stringify({
          messages: all.map((m) => ({ role: m.role, content: m.content })),
        }),
        signal: controller.signal,
      });

      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: "Request failed" }));
        setMessages((p) => [...p, { role: "assistant", content: err.detail || res.statusText }]);
        setStreaming(false);
        return;
      }

      const reader = res.body!.getReader();
      const decoder = new TextDecoder();
      let buf = "";
      let text = "";
      let tools: ToolCall[] = [];

      setMessages((p) => [...p, { role: "assistant", content: "", toolCalls: [] }]);

      const update = () => {
        setMessages((p) => {
          const u = [...p];
          u[u.length - 1] = { ...u[u.length - 1], content: text, toolCalls: [...tools] };
          return u;
        });
      };

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buf += decoder.decode(value, { stream: true });
        const lines = buf.split("\n");
        buf = lines.pop() || "";

        for (const line of lines) {
          if (!line.startsWith("data: ")) continue;
          try {
            const d = JSON.parse(line.slice(6));
            if ("text" in d) { text += d.text; update(); }
            else if ("tool" in d && !("result" in d)) { tools.push({ id: d.id, tool: d.tool, status: "running" }); update(); }
            else if ("result" in d) {
              const tc = tools.find((t) => t.id === d.id);
              if (tc) tc.status = "done";
              if (MUTATING_TOOLS.has(d.tool)) hadMutatingToolRef.current = true;
              update();
            }
          } catch {}
        }
      }
    } catch (e: unknown) {
      if (e instanceof DOMException && e.name === "AbortError") return;
      setMessages((p) => [
        ...p.filter((m) => m.content || m.toolCalls?.length),
        { role: "assistant", content: e instanceof Error ? e.message : "Connection failed" },
      ]);
    } finally {
      setStreaming(false);
      abortRef.current = null;
      if (hadMutatingToolRef.current) onScriptsChanged();
    }
  };

  const onKey = (e: React.KeyboardEvent) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); }
  };

  const clear = () => {
    if (streaming) abortRef.current?.abort();
    setMessages([]);
    setInput("");
  };

  const last = messages[messages.length - 1];
  const thinking = streaming && last?.role === "assistant" && !last.content && !last.toolCalls?.length;

  return (
    <>
      {!open && (
        <button className="chat-fab" onClick={() => setOpen(true)}>
          <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
            <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
          </svg>
        </button>
      )}

      <div className={`chat-drawer ${open ? "open" : ""}`}>
        <div className="chat-bar">
          {messages.length > 0 && <button className="chat-btn" onClick={clear}>clear</button>}
          <button className="chat-btn" onClick={() => setOpen(false)}>esc</button>
        </div>

        <div className="chat-scroll">
          {messages.length === 0 && <div className="chat-nil" />}

          {messages.map((m, i) => (
            <div key={i} className={`chat-row ${m.role}`}>
              {m.content && (
                m.role === "assistant"
                  ? <div className="md"><Markdown>{m.content}</Markdown></div>
                  : <span className="usr">{m.content}</span>
              )}
              {m.toolCalls?.map((tc) => (
                <span key={tc.id} className="tool">
                  <span className={`dot ${tc.status}`} />
                  {tc.tool}
                </span>
              ))}
            </div>
          ))}

          {thinking && <div className="chat-row assistant"><span className="dot running" /></div>}
          <div ref={bottomRef} />
        </div>

        <div className="chat-foot">
          {streaming
            ? <button className="chat-btn stop" onClick={() => abortRef.current?.abort()}>stop</button>
            : <textarea className="chat-in" value={input} onChange={(e) => setInput(e.target.value)} onKeyDown={onKey} placeholder="" rows={1} />
          }
        </div>
      </div>
    </>
  );
}
