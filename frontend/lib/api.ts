import type { DocumentSummary, Health, Source, Usage } from "./types";

// Default to same-origin: the browser calls "/api/..." and the Next.js server
// proxies it to the backend (see next.config.js rewrites). This works from any
// device that can reach the frontend, with no CORS involved.
// Set NEXT_PUBLIC_API_URL only if you want the browser to hit the backend
// directly (then the backend's CORS must allow that origin).
const API_BASE = (process.env.NEXT_PUBLIC_API_URL || "").replace(/\/$/, "");

async function asError(res: Response): Promise<string> {
  try {
    const body = await res.json();
    return body.detail || body.message || `Request failed (${res.status})`;
  } catch {
    return `Request failed (${res.status})`;
  }
}

export async function getHealth(): Promise<Health> {
  const res = await fetch(`${API_BASE}/api/health`, { cache: "no-store" });
  if (!res.ok) throw new Error(await asError(res));
  return res.json();
}

export async function listDocuments(): Promise<DocumentSummary[]> {
  const res = await fetch(`${API_BASE}/api/documents`, { cache: "no-store" });
  if (!res.ok) throw new Error(await asError(res));
  return res.json();
}

export async function uploadDocument(file: File): Promise<DocumentSummary> {
  const form = new FormData();
  form.append("file", file);
  const res = await fetch(`${API_BASE}/api/documents`, {
    method: "POST",
    body: form,
  });
  if (!res.ok) throw new Error(await asError(res));
  return res.json();
}

export async function deleteDocument(documentId: string): Promise<void> {
  const res = await fetch(`${API_BASE}/api/documents/${documentId}`, {
    method: "DELETE",
  });
  if (!res.ok) throw new Error(await asError(res));
}

export interface StreamHandlers {
  onSources?: (sources: Source[]) => void;
  onDelta?: (text: string) => void;
  onDone?: (data: { usage: Usage | null; model: string | null }) => void;
  onError?: (message: string) => void;
}

/**
 * POST /api/chat and consume the SSE stream. Each `data:` line is a JSON event
 * tagged with a `type` (sources | delta | done | error).
 */
export async function streamChat(
  message: string,
  history: { role: string; content: string }[],
  handlers: StreamHandlers,
  signal?: AbortSignal,
): Promise<void> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE}/api/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, history }),
      signal,
    });
  } catch (e) {
    handlers.onError?.(
      e instanceof Error ? e.message : "Could not reach the server.",
    );
    return;
  }

  if (!res.ok || !res.body) {
    handlers.onError?.(await asError(res));
    return;
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    let boundary: number;
    while ((boundary = buffer.indexOf("\n\n")) !== -1) {
      const rawEvent = buffer.slice(0, boundary);
      buffer = buffer.slice(boundary + 2);

      const dataLine = rawEvent
        .split("\n")
        .find((l) => l.startsWith("data:"));
      if (!dataLine) continue;

      const json = dataLine.slice(5).trim();
      if (!json) continue;

      let event: any;
      try {
        event = JSON.parse(json);
      } catch {
        continue;
      }

      switch (event.type) {
        case "sources":
          handlers.onSources?.(event.sources ?? []);
          break;
        case "delta":
          handlers.onDelta?.(event.text ?? "");
          break;
        case "done":
          handlers.onDone?.({ usage: event.usage, model: event.model });
          break;
        case "error":
          handlers.onError?.(event.message ?? "Unknown error.");
          break;
      }
    }
  }
}
