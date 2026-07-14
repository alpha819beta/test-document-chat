"use client";

import { useRef, useState } from "react";
import type { DocumentSummary, Health } from "@/lib/types";

interface Props {
  documents: DocumentSummary[];
  health: Health | null;
  uploading: boolean;
  error: string | null;
  onUpload: (file: File) => void;
  onDelete: (id: string) => void;
}

const ACCEPT = ".pdf,.txt,.md,.markdown,.docx";

export default function Sidebar({
  documents,
  health,
  uploading,
  error,
  onUpload,
  onDelete,
}: Props) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragOver, setDragOver] = useState(false);

  const handleFiles = (files: FileList | null) => {
    if (files && files.length > 0) onUpload(files[0]);
  };

  return (
    <aside className="flex h-full w-80 shrink-0 flex-col border-r border-zinc-800 bg-zinc-900/40">
      <div className="flex items-center gap-2.5 border-b border-zinc-800 px-5 py-4">
        <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-indigo-500/15 text-indigo-400">
          <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
            <path d="M14 2v6h6M16 13H8M16 17H8M10 9H8" />
          </svg>
        </div>
        <div>
          <h1 className="text-sm font-semibold leading-tight">Chat With Your Docs</h1>
          <p className="text-xs text-zinc-500">Grounded, cited answers</p>
        </div>
      </div>

      {/* Upload dropzone */}
      <div className="p-4">
        <button
          type="button"
          onClick={() => inputRef.current?.click()}
          onDragOver={(e) => {
            e.preventDefault();
            setDragOver(true);
          }}
          onDragLeave={() => setDragOver(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragOver(false);
            handleFiles(e.dataTransfer.files);
          }}
          disabled={uploading}
          className={`flex w-full flex-col items-center gap-2 rounded-xl border border-dashed px-4 py-6 text-center transition-colors ${
            dragOver
              ? "border-indigo-500 bg-indigo-500/10"
              : "border-zinc-700 hover:border-zinc-600 hover:bg-zinc-800/40"
          } ${uploading ? "cursor-wait opacity-60" : "cursor-pointer"}`}
        >
          {uploading ? (
            <Spinner />
          ) : (
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" className="text-zinc-400">
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4M17 8l-5-5-5 5M12 3v12" />
            </svg>
          )}
          <span className="text-sm font-medium text-zinc-300">
            {uploading ? "Processing…" : "Upload a document"}
          </span>
          <span className="text-xs text-zinc-500">
            Drag & drop or click · PDF, TXT, MD, DOCX
          </span>
        </button>
        <input
          ref={inputRef}
          type="file"
          accept={ACCEPT}
          className="hidden"
          onChange={(e) => {
            handleFiles(e.target.files);
            e.target.value = "";
          }}
        />
        {error && (
          <p className="mt-2 rounded-lg bg-red-500/10 px-3 py-2 text-xs text-red-400">
            {error}
          </p>
        )}
      </div>

      {/* Document list */}
      <div className="flex items-center justify-between px-5 pb-2">
        <span className="text-xs font-medium uppercase tracking-wide text-zinc-500">
          Documents
        </span>
        <span className="text-xs text-zinc-600">{documents.length}</span>
      </div>
      <div className="flex-1 space-y-1 overflow-y-auto px-3 pb-3">
        {documents.length === 0 ? (
          <p className="px-2 py-6 text-center text-xs text-zinc-600">
            No documents yet. Upload one to start asking questions.
          </p>
        ) : (
          documents.map((doc) => (
            <div
              key={doc.document_id}
              className="group flex items-center gap-2 rounded-lg px-2.5 py-2 hover:bg-zinc-800/60"
            >
              <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" className="shrink-0 text-zinc-500">
                <path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
                <path d="M14 2v6h6" />
              </svg>
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm text-zinc-200" title={doc.filename}>
                  {doc.filename}
                </p>
                <p className="text-xs text-zinc-500">{doc.num_chunks} chunks</p>
              </div>
              <button
                onClick={() => onDelete(doc.document_id)}
                className="shrink-0 rounded p-1 text-zinc-600 opacity-0 transition-opacity hover:text-red-400 group-hover:opacity-100"
                title="Delete document"
              >
                <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round">
                  <path d="M3 6h18M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6m3 0V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2" />
                </svg>
              </button>
            </div>
          ))
        )}
      </div>

      {/* Health footer */}
      <div className="border-t border-zinc-800 px-5 py-3 text-xs text-zinc-500">
        <HealthRow health={health} />
      </div>
    </aside>
  );
}

function HealthRow({ health }: { health: Health | null }) {
  if (!health) {
    return <span className="text-zinc-600">Connecting to backend…</span>;
  }
  const ok = health.status === "ok";
  return (
    <div className="space-y-1">
      <div className="flex items-center gap-2">
        <span
          className={`h-1.5 w-1.5 rounded-full ${ok ? "bg-emerald-400" : "bg-amber-400"}`}
        />
        <span>{ok ? "Backend healthy" : "Backend degraded"}</span>
      </div>
      <div className="truncate text-zinc-600" title={health.llm_model}>
        {health.llm_model}
      </div>
      {!health.anthropic_configured && (
        <div className="text-amber-500">⚠ ANTHROPIC_API_KEY not set</div>
      )}
    </div>
  );
}

function Spinner() {
  return (
    <svg className="h-5 w-5 animate-spin text-indigo-400" viewBox="0 0 24 24" fill="none">
      <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
      <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 0 1 8-8V0C5.4 0 0 5.4 0 12h4z" />
    </svg>
  );
}
