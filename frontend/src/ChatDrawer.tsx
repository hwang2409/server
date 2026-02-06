import { useState, useRef, useEffect, useCallback } from "react";
import Markdown from "react-markdown";
import { getAuthToken } from "./api";
import "./ChatDrawer.css";

const API_BASE = "http://localhost:8001";
const STORAGE_KEY = "chatMessages";

const MUTATING_TOOLS = new Set([
  "create_script", "edit_script", "delete_script",
  "start_service", "stop_service", "restart_service",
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
  } catch {
    // quota exceeded — silently ignore
  }
}

interface ChatDrawerProps {
  onScriptsChanged: () => void;
}

export function ChatDrawer({ onScriptsChanged }: ChatDrawerProps) {
  const [open, setOpen] = useState(false);
  const [messages, setMessages] = useState<Message[]>(loadMessages);
  const [input, setInput] = useState("");
  const [streaming, setStreaming] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const abortRef = useRef<AbortController | null>(null);
  const hadMutatingToolRef = useRef(false);

  const scrollToBottom = useCallback(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, []);

  useEffect(() => {
    scrollToBottom();
  }, [messages, scrollToBottom]);

  // Persist messages on change (skip empty/streaming placeholder)
  useEffect(() => {
    const toSave = messages.filter((m) => m.content || m.toolCalls?.length);
    saveMessages(toSave);
  }, [messages]);

  const sendMessage = async () => {
    const text = input.trim();
    if (!text || streaming) return;

    const userMessage: Message = { role: "user", content: text };
    const allMessages = [...messages, userMessage];
    setMessages(allMessages);
    setInput("");
    setStreaming(true);
    hadMutatingToolRef.current = false;

    const apiMessages = allMessages.map((m) => ({
      role: m.role,
      content: m.content,
    }));

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      const res = await fetch(`${API_BASE}/api/chat/`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${getAuthToken()}`,
        },
        body: JSON.stringify({ messages: apiMessages }),
        signal: controller.signal,
      });

      if (!res.ok) {
        const err = await res.json().catch(() => ({ detail: "Chat request failed" }));
        setMessages((prev) => [
          ...prev,
          { role: "assistant", content: `Error: ${err.detail || res.statusText}` },
        ]);
        setStreaming(false);
        return;
      }

      const reader = res.body!.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      let assistantText = "";
      let toolCalls: ToolCall[] = [];

      setMessages((prev) => [
        ...prev,
        { role: "assistant", content: "", toolCalls: [] },
      ]);

      const updateAssistant = (text: string, tools: ToolCall[]) => {
        setMessages((prev) => {
          const updated = [...prev];
          const last = updated[updated.length - 1];
          if (last.role === "assistant") {
            updated[updated.length - 1] = {
              ...last,
              content: text,
              toolCalls: [...tools],
            };
          }
          return updated;
        });
      };

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() || "";

        for (const line of lines) {
          if (line.startsWith("event: ")) continue;
          if (line.startsWith("data: ")) {
            const dataStr = line.slice(6);
            try {
              const data = JSON.parse(dataStr);

              if ("text" in data) {
                assistantText += data.text;
                updateAssistant(assistantText, toolCalls);
              } else if ("tool" in data && "id" in data && !("result" in data)) {
                toolCalls.push({ id: data.id, tool: data.tool, status: "running" });
                updateAssistant(assistantText, toolCalls);
              } else if ("result" in data && "id" in data) {
                const tc = toolCalls.find((t) => t.id === data.id);
                if (tc) tc.status = "done";
                if (MUTATING_TOOLS.has(data.tool)) hadMutatingToolRef.current = true;
                updateAssistant(assistantText, toolCalls);
              }
            } catch {
              // skip
            }
          }
        }
      }
    } catch (e: unknown) {
      if (e instanceof DOMException && e.name === "AbortError") return;
      setMessages((prev) => [
        ...prev.filter((m) => m.content !== "" || m.toolCalls?.length),
        {
          role: "assistant",
          content: `Error: ${e instanceof Error ? e.message : "Connection failed"}`,
        },
      ]);
    } finally {
      setStreaming(false);
      abortRef.current = null;
      if (hadMutatingToolRef.current) onScriptsChanged();
    }
  };

  const stopStreaming = () => {
    abortRef.current?.abort();
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      sendMessage();
    }
  };

  const clearChat = () => {
    if (streaming) abortRef.current?.abort();
    setMessages([]);
    setInput("");
  };

  return (
    <>
      <button
        className={`chat-fab ${open ? "chat-fab-hidden" : ""}`}
        onClick={() => setOpen(true)}
        title="Chat"
      >
        <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
          <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
        </svg>
      </button>

      <div className={`chat-drawer ${open ? "chat-drawer-open" : ""}`}>
        <div className="chat-header">
          <span className="chat-title">chat</span>
          <div className="chat-header-actions">
            {messages.length > 0 && (
              <button className="chat-header-btn" onClick={clearChat}>clear</button>
            )}
            <button className="chat-header-btn" onClick={() => setOpen(false)}>close</button>
          </div>
        </div>

        <div className="chat-messages">
          {messages.length === 0 && (
            <div className="chat-empty">ask about scripts</div>
          )}

          {messages.map((msg, i) => (
            <div key={i} className={`chat-msg chat-msg-${msg.role}`}>
              {msg.content && (
                msg.role === "assistant"
                  ? <div className="chat-md"><Markdown>{msg.content}</Markdown></div>
                  : <span className="chat-text">{msg.content}</span>
              )}
              {msg.toolCalls && msg.toolCalls.length > 0 && (
                <div className="chat-tools">
                  {msg.toolCalls.map((tc) => (
                    <span key={tc.id} className="chat-tool">
                      <span className={`chat-dot chat-dot-${tc.status}`} />
                      {tc.tool}
                    </span>
                  ))}
                </div>
              )}
            </div>
          ))}
          {streaming && messages[messages.length - 1]?.content === "" && !messages[messages.length - 1]?.toolCalls?.length && (
            <div className="chat-msg chat-msg-assistant">
              <span className="chat-thinking" />
            </div>
          )}
          <div ref={messagesEndRef} />
        </div>

        <div className="chat-input-area">
          {streaming ? (
            <button className="chat-stop-btn" onClick={stopStreaming}>stop</button>
          ) : (
            <textarea
              className="chat-input"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="message"
              rows={1}
            />
          )}
        </div>
      </div>
    </>
  );
}
