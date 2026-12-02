import { useCallback, useEffect, useRef, useState } from "react";
import { deleteDoc, listDocs, uploadDoc } from "../api";
import type { Doc } from "../types";

interface Props {
  selected: string[];
  onSelect: (ids: string[]) => void;
}

const badge = {
  ready: "bg-green-100 text-green-700",
  processing: "bg-amber-100 text-amber-700",
  failed: "bg-red-100 text-red-700",
};

export default function DocumentPanel({ selected, onSelect }: Props) {
  const [docs, setDocs] = useState<Doc[]>([]);
  const [error, setError] = useState("");
  const [uploading, setUploading] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);

  const refresh = useCallback(() => {
    listDocs().then(setDocs).catch(e => setError(e.message));
  }, []);

  useEffect(refresh, [refresh]);

  // poll every 2s, only while something is still processing
  const anyProcessing = docs.some(d => d.status === "processing");
  useEffect(() => {
    if (!anyProcessing) return;
    const t = setInterval(refresh, 2000);
    return () => clearInterval(t);
  }, [anyProcessing, refresh]);

  async function onFiles(files: FileList | null) {
    if (!files?.length) return;
    setError("");
    setUploading(true);
    try {
      for (const f of Array.from(files)) await uploadDoc(f);
      refresh();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setUploading(false);
      if (inputRef.current) inputRef.current.value = "";
    }
  }

  async function remove(id: string) {
    await deleteDoc(id);
    onSelect(selected.filter(s => s !== id));
    refresh();
  }

  function toggle(id: string) {
    onSelect(selected.includes(id) ? selected.filter(s => s !== id) : [...selected, id]);
  }

  return (
    <aside className="flex h-full flex-col border-r border-slate-200 bg-white">
      <div className="border-b border-slate-200 p-4">
        <h2 className="mb-3 text-sm font-semibold text-slate-700">Documents</h2>
        <label className="flex cursor-pointer flex-col items-center rounded-lg border-2 border-dashed border-slate-300 p-4 text-sm text-slate-500 hover:border-indigo-400 hover:text-indigo-600">
          {uploading ? "Uploading..." : "Click to upload PDF, TXT or MD"}
          <input
            ref={inputRef}
            type="file"
            multiple
            accept=".pdf,.txt,.md"
            className="hidden"
            onChange={e => onFiles(e.target.files)}
          />
        </label>
        {error && <p className="mt-2 text-xs text-red-600">{error}</p>}
      </div>

      <ul className="flex-1 space-y-2 overflow-y-auto p-4">
        {docs.length === 0 && <li className="text-sm text-slate-400">No documents yet.</li>}
        {docs.map(d => (
          <li key={d._id} className="rounded-lg border border-slate-200 p-3">
            <div className="flex items-start gap-2">
              <input
                type="checkbox"
                className="mt-1"
                disabled={d.status !== "ready"}
                checked={selected.includes(d._id)}
                onChange={() => toggle(d._id)}
              />
              <div className="min-w-0 flex-1">
                <p className="truncate text-sm font-medium text-slate-800">{d.filename}</p>
                <div className="mt-1 flex items-center gap-2 text-xs">
                  <span className={`rounded-full px-2 py-0.5 ${badge[d.status]}`}>{d.status}</span>
                  {d.status === "ready" && <span className="text-slate-400">{d.chunks} chunks</span>}
                </div>
                {d.error && <p className="mt-1 text-xs text-red-600">{d.error}</p>}
              </div>
              <button
                onClick={() => remove(d._id)}
                className="text-xs text-slate-400 hover:text-red-600"
                aria-label={`Delete ${d.filename}`}
              >
                ✕
              </button>
            </div>
          </li>
        ))}
      </ul>

      <p className="border-t border-slate-200 p-3 text-xs text-slate-400">
        {selected.length === 0 ? "Searching all documents" : `Searching ${selected.length} selected`}
      </p>
    </aside>
  );
}