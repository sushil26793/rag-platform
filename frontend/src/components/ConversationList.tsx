import { useEffect, useState } from "react";
import { deleteConversation, listConversations } from "../api";
import type { ConvSummary } from "../types";

interface Props {
  activeId: string | null;
  version: number; // changes whenever the list should be reloaded
  onSelect: (id: string) => void;
  onNew: () => void;
  onDeleted: (id: string) => void;
}

export default function ConversationList({ activeId, version, onSelect, onNew, onDeleted }: Props) {
  const [items, setItems] = useState<ConvSummary[]>([]);

  useEffect(() => {
    listConversations().then(setItems).catch(() => setItems([]));
  }, [version]);

  async function remove(id: string) {
    await deleteConversation(id);
    setItems(prev => prev.filter(c => c._id !== id));
    onDeleted(id);
  }

  return (
    <aside className="flex h-full flex-col border-r border-slate-200 bg-slate-100">
      <div className="p-3">
        <button
          onClick={onNew}
          className="w-full rounded-lg bg-indigo-600 py-2 text-sm text-white hover:bg-indigo-700"
        >
          + New chat
        </button>
      </div>
      <ul className="flex-1 space-y-1 overflow-y-auto px-2 pb-2">
        {items.length === 0 && <li className="p-2 text-xs text-slate-400">No conversations yet.</li>}
        {items.map(c => (
          <li
            key={c._id}
            className={`group flex items-center rounded-lg px-2 py-2 text-sm ${
              c._id === activeId ? "bg-white shadow-sm" : "hover:bg-slate-200"
            }`}
          >
            <button onClick={() => onSelect(c._id)} className="min-w-0 flex-1 truncate text-left text-slate-700">
              {c.title}
            </button>
            <button
              onClick={() => remove(c._id)}
              aria-label="Delete conversation"
              className="ml-2 hidden text-xs text-slate-400 hover:text-red-600 group-hover:block"
            >
              ✕
            </button>
          </li>
        ))}
      </ul>
    </aside>
  );
}