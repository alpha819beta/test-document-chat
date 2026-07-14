"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import ChatMessage from "@/components/ChatMessage";
import Composer from "@/components/Composer";
import Sidebar from "@/components/Sidebar";
import {
  deleteDocument,
  getHealth,
  listDocuments,
  streamChat,
  uploadDocument,
} from "@/lib/api";
import type { ChatMessage as Message, DocumentSummary, Health } from "@/lib/types";

const SUGGESTIONS = [
  "Summarize the key points.",
  "What are the main conclusions?",
  "List any action items or next steps.",
];

export default function Home() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [documents, setDocuments] = useState<DocumentSummary[]>([]);
  const [health, setHealth] = useState<Health | null>(null);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const scrollRef = useRef<HTMLDivElement>(null);

  const refreshDocuments = useCallback(async () => {
    try {
      setDocuments(await listDocuments());
    } catch {
      /* surfaced via health */
    }
  }, []);

  useEffect(() => {
    getHealth().then(setHealth).catch(() => setHealth(null));
    refreshDocuments();
  }, [refreshDocuments]);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages]);

  const patchMessage = (id: string, patch: Partial<Message>) =>
    setMessages((prev) => prev.map((m) => (m.id === id ? { ...m, ...patch } : m)));

  const appendDelta = (id: string, text: string) =>
    setMessages((prev) =>
      prev.map((m) => (m.id === id ? { ...m, content: m.content + text } : m)),
    );

  const handleUpload = async (file: File) => {
    setUploading(true);
    setUploadError(null);
    try {
      await uploadDocument(file);
      await refreshDocuments();
      getHealth().then(setHealth).catch(() => {});
    } catch (e) {
      setUploadError(e instanceof Error ? e.message : "Upload failed.");
    } finally {
      setUploading(false);
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await deleteDocument(id);
      await refreshDocuments();
    } catch {
      /* ignore */
    }
  };

  const send = async (text: string) => {
    if (busy) return;
    setBusy(true);

    const history = messages
      .filter((m) => !m.error && m.content.trim())
      .map((m) => ({ role: m.role, content: m.content }));

    const userMsg: Message = {
      id: crypto.randomUUID(),
      role: "user",
      content: text,
    };
    const assistantId = crypto.randomUUID();
    const assistantMsg: Message = {
      id: assistantId,
      role: "assistant",
      content: "",
      streaming: true,
    };
    setMessages((prev) => [...prev, userMsg, assistantMsg]);

    await streamChat(text, history, {
      onSources: (sources) => patchMessage(assistantId, { sources }),
      onDelta: (delta) => appendDelta(assistantId, delta),
      onDone: ({ usage, model }) =>
        patchMessage(assistantId, { usage, model, streaming: false }),
      onError: (message) =>
        patchMessage(assistantId, {
          content: message,
          error: true,
          streaming: false,
        }),
    });

    // Ensure the streaming cursor is cleared even if no explicit done arrived.
    patchMessage(assistantId, { streaming: false });
    setBusy(false);
  };

  const empty = messages.length === 0;

  return (
    <div className="flex h-screen w-full overflow-hidden">
      <Sidebar
        documents={documents}
        health={health}
        uploading={uploading}
        error={uploadError}
        onUpload={handleUpload}
        onDelete={handleDelete}
      />

      <main className="flex min-w-0 flex-1 flex-col bg-zinc-950">
        <div ref={scrollRef} className="flex-1 overflow-y-auto">
          {empty ? (
            <EmptyState
              hasDocs={documents.length > 0}
              onPick={(s) => send(s)}
            />
          ) : (
            <div className="mx-auto max-w-3xl space-y-6 px-4 py-6">
              {messages.map((m) => (
                <ChatMessage key={m.id} message={m} />
              ))}
            </div>
          )}
        </div>

        <Composer onSend={send} disabled={busy} />
      </main>
    </div>
  );
}

function EmptyState({
  hasDocs,
  onPick,
}: {
  hasDocs: boolean;
  onPick: (s: string) => void;
}) {
  return (
    <div className="flex h-full flex-col items-center justify-center px-6 text-center">
      <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-indigo-500/15 text-indigo-400">
        <svg width="28" height="28" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round">
          <path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z" />
        </svg>
      </div>
      <h2 className="text-xl font-semibold text-zinc-100">
        Chat with your documents
      </h2>
      <p className="mt-2 max-w-md text-sm text-zinc-500">
        {hasDocs
          ? "Ask anything about your uploaded documents. Every answer is grounded in the source text and cited."
          : "Upload a document from the sidebar to get started. Answers will be grounded in your files and cited."}
      </p>

      {hasDocs && (
        <div className="mt-6 flex flex-wrap justify-center gap-2">
          {SUGGESTIONS.map((s) => (
            <button
              key={s}
              onClick={() => onPick(s)}
              className="rounded-full border border-zinc-800 bg-zinc-900 px-3.5 py-1.5 text-sm text-zinc-300 transition-colors hover:border-zinc-700 hover:bg-zinc-800"
            >
              {s}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
