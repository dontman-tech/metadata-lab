import { useMemo, useRef } from "react";
import { classNames } from "../lib/format";

function escapeHtml(value: string): string {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;");
}

function highlightXml(code: string): string {
  const pattern =
    /(<!--[\s\S]*?-->|<!\[CDATA\[[\s\S]*?\]\]>|<\?[\s\S]*?\?>|<\/?[A-Za-z_][\w:.-]*|"[^"]*"|'[^']*'|[A-Za-z_][\w:.-]*(?=\s*=)|\/?>)/g;
  let output = "";
  let lastIndex = 0;
  let match: RegExpExecArray | null;

  while ((match = pattern.exec(code)) !== null) {
    output += escapeHtml(code.slice(lastIndex, match.index));
    const token = match[0];
    let className = "tok-attr";
    if (token.startsWith("<!--") || token.startsWith("<![CDATA[")) {
      className = "tok-comment";
    } else if (token.startsWith("<?")) {
      className = "tok-pi";
    } else if (token.startsWith("</") || token.startsWith("<")) {
      className = "tok-tag";
    } else if (token === "/>" || token === ">") {
      className = "tok-punct";
    } else if (token.startsWith('"') || token.startsWith("'")) {
      className = "tok-str";
    }
    output += `<span class="${className}">${escapeHtml(token)}</span>`;
    lastIndex = pattern.lastIndex;
  }
  output += escapeHtml(code.slice(lastIndex));
  return output;
}

function highlightJson(code: string): string {
  const pattern =
    /("(?:\\.|[^"\\])*")(\s*:)?|\b(true|false|null)\b|-?\b\d+(?:\.\d+)?(?:[eE][+-]?\d+)?\b/g;
  let output = "";
  let lastIndex = 0;
  let match: RegExpExecArray | null;

  while ((match = pattern.exec(code)) !== null) {
    output += escapeHtml(code.slice(lastIndex, match.index));
    if (match[1]) {
      output += `<span class="${match[2] ? "tok-attr" : "tok-str"}">${escapeHtml(match[1])}</span>`;
      if (match[2]) output += escapeHtml(match[2]);
    } else if (match[3]) {
      output += `<span class="tok-bool">${escapeHtml(match[0])}</span>`;
    } else {
      output += `<span class="tok-num">${escapeHtml(match[0])}</span>`;
    }
    lastIndex = pattern.lastIndex;
  }
  output += escapeHtml(code.slice(lastIndex));
  return output;
}

export function CodeEditor({
  value,
  onChange,
  language = "text",
  errorLine = null,
  height = "440px",
  readOnly = false,
  placeholder,
}: {
  value: string;
  onChange: (value: string) => void;
  language?: "xml" | "json" | "text";
  errorLine?: number | null;
  height?: string;
  readOnly?: boolean;
  placeholder?: string;
}) {
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const highlightRef = useRef<HTMLPreElement>(null);
  const gutterRef = useRef<HTMLDivElement>(null);

  const highlighted = useMemo(() => {
    if (language === "xml") return highlightXml(value);
    if (language === "json") return highlightJson(value);
    return escapeHtml(value);
  }, [value, language]);

  const lines = useMemo(() => value.split("\n"), [value]);

  const syncScroll = () => {
    const input = inputRef.current;
    if (!input) return;
    if (highlightRef.current) {
      highlightRef.current.scrollTop = input.scrollTop;
      highlightRef.current.scrollLeft = input.scrollLeft;
    }
    if (gutterRef.current) {
      gutterRef.current.scrollTop = input.scrollTop;
    }
  };

  return (
    <div className="code-editor" style={{ height }}>
      <div className="code-gutter" ref={gutterRef} aria-hidden="true">
        {lines.map((_, index) => (
          <span
            key={index}
            className={classNames(
              "code-line-number",
              errorLine === index + 1 && "is-error",
            )}
          >
            {index + 1}
          </span>
        ))}
      </div>
      <div className="code-scroll">
        <pre
          className="code-highlight"
          ref={highlightRef}
          aria-hidden="true"
          dangerouslySetInnerHTML={{ __html: `${highlighted}\n` }}
        />
        <textarea
          ref={inputRef}
          className="code-input"
          value={value}
          onChange={(event) => onChange(event.target.value)}
          onScroll={syncScroll}
          onKeyDown={(event) => {
            if (event.key === "Tab") {
              event.preventDefault();
              const element = event.currentTarget;
              const start = element.selectionStart;
              const end = element.selectionEnd;
              const next = `${value.slice(0, start)}  ${value.slice(end)}`;
              onChange(next);
              requestAnimationFrame(() => {
                element.selectionStart = start + 2;
                element.selectionEnd = start + 2;
              });
            }
          }}
          spellCheck={false}
          autoCapitalize="off"
          autoCorrect="off"
          readOnly={readOnly}
          placeholder={placeholder}
          aria-label="Code editor"
        />
      </div>
    </div>
  );
}
