import { useEffect, useRef, useState } from "react";
import { getConversation, streamChat } from "../api";
import type { Citation, Message } from "../types";


interface Props {
  docIds: string[];
  conversationId: string | null;          // which chat to show
  onActivity: (id: string) => void;       // tell App a chat was created/updated
  onNew: () => void;
}

export default function Chat({ docIds, conversationId, onActivity, onNew }: Props) {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [convId, setConvId] = useState<string | null>(conversationId);
  const [open, setOpen] = useState<Citation | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);
  const abortRef = useRef<AbortController | null>(null);

    useEffect(() => {
    if (!conversationId) return;
    let cancelled = false;
    getConversation(conversationId)
      .then(c => !cancelled && setMessages(c.messages))
      .catch(() => !cancelled && onNew()); // deleted or missing: start fresh
    return () => {
      cancelled = true; };
  }, []); // runs once; App remounts this component when the chat changes
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  function patchLast(fn: (m: Message) => Message) {
    setMessages(prev => prev.map((m, i) => (i === prev.length - 1 ? fn(m) : m)));
  }

  async function send() {
    const question = input.trim();
    if (!question || busy) return;
    setInput("");
    setOpen(null);
    setBusy(true);
    setMessages(prev => [
      ...prev,
      { role: "user", content: question },
      { role: "assistant", content: "" },
    ]);

    const controller = new AbortController();
    abortRef.current = controller;

    try {
      await streamChat(
        { question, conversation_id: convId, doc_ids: docIds.length ? docIds : null },
        e => {
          if (e.event === "meta") { setConvId(e.data.conversation_id); onActivity(e.data.conversation_id); }
          if (e.event === "token") patchLast(m => ({ ...m, content: m.content + e.data.text }));
          if (e.event === "done") { patchLast(m => ({ ...m, citations: e.data.citations })); if (convId) onActivity(convId); }
          if (e.event === "error") patchLast(m => ({ ...m, content: `Error: ${e.data.message}` }));
        },
        controller.signal
      );
    } catch (err) {
      if ((err as Error).name !== "AbortError") {
        patchLast(m => ({ ...m, content: `Error: ${(err as Error).message}` }));
      }
    } finally {
      setBusy(false);
    }
  }

  function newChat() {
    abortRef.current?.abort();
    setMessages([]);
    setConvId(null);
    setOpen(null);
  }

    useEffect(() => () => abortRef.current?.abort(), []);

  return (
    <section className="flex h-full flex-col bg-slate-50">
      <header className="flex items-center justify-between border-b border-slate-200 bg-white px-6 py-3">
        <h1 className="text-sm font-semibold text-slate-700">Knowledge Assistant</h1>
        <button onClick={newChat} className="text-xs text-indigo-600 hover:underline">
          New chat
        </button>
      </header>

      <div className="flex-1 space-y-4 overflow-y-auto px-6 py-4">
        {messages.length === 0 && (
          <p className="mt-20 text-center text-sm text-slate-400">
            Upload a document, then ask a question about it.
          </p>
        )}

        {messages.map((m, i) => (
          <div key={i} className={m.role === "user" ? "flex justify-end" : "flex justify-start"}>
            <div
              className={`max-w-[75%] whitespace-pre-wrap rounded-2xl px-4 py-2 text-sm ${
                m.role === "user" ? "bg-indigo-600 text-white" : "bg-white text-slate-800 shadow-sm"
              }`}
            >
              {m.content || (busy && i === messages.length - 1 ? "Thinking..." : "")}

              {m.citations && m.citations.length > 0 && (
                <div className="mt-3 flex flex-wrap gap-2 border-t border-slate-100 pt-2">
                  {m.citations.map(c => (
                    <button
                      key={c.n}
                      onClick={() => setOpen(open?.n === c.n && open.text === c.text ? null : c)}
                      className="rounded-full bg-indigo-50 px-2 py-0.5 text-xs text-indigo-700 hover:bg-indigo-100"
                    >
                      [{c.n}] {c.filename} p.{c.page}
                    </button>
                  ))}
                </div>
              )}
            </div>
          </div>
        ))}

        {open && (
          <div className="rounded-lg border border-indigo-200 bg-indigo-50 p-3 text-xs text-slate-700">
            <p className="mb-1 font-semibold">
              {open.filename}, page {open.page}
            </p>
            <p className="whitespace-pre-wrap">{open.text}</p>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      <form
        onSubmit={e => {
          e.preventDefault();
          send();
        }}
        className="flex gap-2 border-t border-slate-200 bg-white p-4"
      >
        <input
          value={input}
          onChange={e => setInput(e.target.value)}
          placeholder="Ask about your documents..."
          className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-indigo-500"
        />
        <button
          disabled={busy || !input.trim()}
          className="rounded-lg bg-indigo-600 px-4 py-2 text-sm text-white disabled:opacity-50"
        >
          {busy ? "..." : "Send"}
        </button>
      </form>
    </section>
  );
}