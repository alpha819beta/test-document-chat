"use client";

import { useState } from "react";
import type { ChatMessage as Message } from "@/lib/types";

/**
 * Render assistant text, turning inline [n] citation markers into small badges
 * so they visually connect to the Sources list below.
 */
function renderWithCitations(text: string) {
  const parts = text.split(/(\[\d+\])/g);
  return parts.map((part, i) => {
    const match = part.match(/^\[(\d+)\]$/);
    if (match) {
      return (
        <sup
          key={i}
          className="mx-0.5 rounded bg-indigo-500/20 px-1 text-[0.65rem] font-semibold text-indigo-300"
        >
          {match[1]}
        </sup>
      );
    }
    return <span key={i}>{part}</span>;
  });
}

export default function ChatMessage({ message }: { message: Message }) {
  const isUser = message.role === "user";

  if (isUser) {
    return (
      <div className="flex animate-fade-in justify-end">
        <div className="max-w-[80%] whitespace-pre-wrap rounded-2xl rounded-br-md bg-indigo-600 px-4 py-2.5 text-[0.95rem] leading-relaxed text-white">
          {message.content}
        </div>
      </div>
    );
  }

  return (
    <div className="flex animate-fade-in gap-3">
      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-zinc-800 text-indigo-400">
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
          <path d="M12 8V4H8M4 8h16v12a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2zM2 14h2M20 14h2M15 13v2M9 13v2" />
        </svg>
      </div>
      <div className="min-w-0 flex-1 space-y-3">
        <div
          className={`whitespace-pre-wrap text-[0.95rem] leading-relaxed ${
            message.error ? "text-red-400" : "text-zinc-100"
          }`}
        >
          {renderWithCitations(message.content)}
          {message.streaming && (
            <span className="ml-0.5 inline-block h-4 w-1.5 translate-y-0.5 animate-blink bg-indigo-400" />
          )}
        </div>

        {message.sources && message.sources.length > 0 && (
          <Sources message={message} />
        )}

        {message.usage && (
          <p className="text-xs text-zinc-600">
            {message.usage.input_tokens.toLocaleString()} in ·{" "}
            {message.usage.output_tokens.toLocaleString()} out
            {message.model ? ` · ${message.model}` : ""}
          </p>
        )}
      </div>
    </div>
  );
}

function Sources({ message }: { message: Message }) {
  const [open, setOpen] = useState(false);
  const sources = message.sources ?? [];

  return (
    <div className="rounded-xl border border-zinc-800 bg-zinc-900/50">
      <button
        onClick={() => setOpen((o) => !o)}
        className="flex w-full items-center justify-between px-3.5 py-2.5 text-xs font-medium text-zinc-400 hover:text-zinc-200"
      >
        <span className="flex items-center gap-2">
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z" />
          </svg>
          {sources.length} source{sources.length > 1 ? "s" : ""}
        </span>
        <svg
          width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"
          className={`transition-transform ${open ? "rotate-180" : ""}`}
        >
          <path d="M6 9l6 6 6-6" />
        </svg>
      </button>
      {open && (
        <ul className="space-y-2 border-t border-zinc-800 px-3.5 py-3">
          {sources.map((s) => (
            <li key={`${s.document_id}-${s.chunk_index}`} className="text-xs">
              <div className="mb-1 flex items-center gap-2">
                <span className="flex h-4 min-w-4 items-center justify-center rounded bg-indigo-500/20 px-1 text-[0.65rem] font-semibold text-indigo-300">
                  {s.index}
                </span>
                <span className="truncate font-medium text-zinc-300" title={s.filename}>
                  {s.filename}
                  {s.page ? `, p.${s.page}` : ""}
                </span>
                <span className="ml-auto shrink-0 text-zinc-600">
                  {(s.score * 100).toFixed(0)}%
                </span>
              </div>
              <p className="line-clamp-2 text-zinc-500">{s.snippet}…</p>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
