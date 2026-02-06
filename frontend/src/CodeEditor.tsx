import { useState, useMemo } from "react";
import CodeMirror from "@uiw/react-codemirror";
import { python } from "@codemirror/lang-python";
import { oneDark } from "@codemirror/theme-one-dark";
import { vim } from "@replit/codemirror-vim";
import "./CodeEditor.css";

interface CodeEditorProps {
  value: string;
  onChange: (value: string) => void;
  filename?: string;
}

export function CodeEditor({ value, onChange, filename }: CodeEditorProps) {
  const lineCount = value.split("\n").length;
  const [vimMode, setVimMode] = useState(() => localStorage.getItem("editorVimMode") === "true");

  const toggleVim = () => {
    const next = !vimMode;
    setVimMode(next);
    localStorage.setItem("editorVimMode", String(next));
  };

  const extensions = useMemo(
    () => (vimMode ? [vim(), python()] : [python()]),
    [vimMode]
  );

  return (
    <div className="code-editor">
      <div className="code-editor-header">
        <span className="code-editor-filename">{filename || "untitled.py"}</span>
        <div className="code-editor-header-right">
          <button
            className={`vim-toggle ${vimMode ? "vim-active" : ""}`}
            onClick={toggleVim}
            title={vimMode ? "Disable Vim mode" : "Enable Vim mode"}
          >
            Vim
          </button>
          <span className="code-editor-info">{lineCount} lines</span>
        </div>
      </div>
      <div className="code-editor-body">
        <CodeMirror
          key={vimMode ? "vim" : "normal"}
          value={value}
          onChange={onChange}
          extensions={extensions}
          theme={oneDark}
          basicSetup={{
            lineNumbers: true,
            highlightActiveLineGutter: true,
            highlightActiveLine: true,
            foldGutter: true,
            bracketMatching: true,
            closeBrackets: true,
            autocompletion: true,
            indentOnInput: true,
          }}
          style={{ height: "100%", overflow: "auto" }}
        />
      </div>
    </div>
  );
}
