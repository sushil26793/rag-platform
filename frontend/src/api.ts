import type { Citation, ConvSummary, Doc, Message } from "./types";

const BASE = import.meta.env.VITE_API_URL ?? "http://localhost:8000";
const KEY = import.meta.env.VITE_API_KEY ?? "";
const auth = { "X-API-Key": KEY };

async function json<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail ?? `Request failed (${res.status})`);
  }
  return res.json();
}

export const listDocs = () => fetch(`${BASE}/documents`, { headers: auth }).then(r => json<Doc[]>(r));

export const uploadDoc = (file: File) => {
  const form = new FormData();
  form.append("file", file);
  return fetch(`${BASE}/documents`, { method: "POST", body: form, headers: auth }).then(r =>
    json<{ id: string; status: string; duplicate: boolean }>(r)
  );
};

export const deleteDoc = (id: string) =>
  fetch(`${BASE}/documents/${id}`, { method: "DELETE", headers: auth }).then(r => json(r));

export type StreamEvent =
  | { event: "meta"; data: { conversation_id: string } }
  | { event: "rewrite"; data: { standalone: string } }
  | { event: "token"; data: { text: string } }
  | { event: "done"; data: { citations: Citation[] } }
  | { event: "error"; data: { message: string } };

export async function streamChat(
  body: { question: string; conversation_id?: string | null; doc_ids?: string[] | null },
  onEvent: (e: StreamEvent) => void,
  signal?: AbortSignal
) {
  const res = await fetch(`${BASE}/chat/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...auth },
    body: JSON.stringify(body),
    signal,
  });
  if (!res.ok || !res.body) throw new Error(`Chat failed (${res.status})`);

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    // one SSE message ends with a blank line
    const frames = buffer.split("\n\n");
    buffer = frames.pop() ?? ""; // last piece may be incomplete, keep it

    for (const frame of frames) {
      const event = /^event: (.*)$/m.exec(frame)?.[1];
      const data = /^data: (.*)$/m.exec(frame)?.[1];
      if (event && data) onEvent({ event, data: JSON.parse(data) } as StreamEvent);
    }
  }
}

export const listConversations = () =>
  fetch(`${BASE}/conversations`, { headers: auth }).then(r => json<ConvSummary[]>(r));

export const getConversation = (id: string) =>
  fetch(`${BASE}/conversations/${id}`, { headers: auth }).then(r =>
    json<{ _id: string; messages: Message[] }>(r)
  );

export const deleteConversation = (id: string) =>
  fetch(`${BASE}/conversations/${id}`, { method: "DELETE", headers: auth }).then(r => json(r));