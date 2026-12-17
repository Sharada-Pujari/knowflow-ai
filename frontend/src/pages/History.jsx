import { useEffect, useState } from "react";
import { api } from "../api";

export default function History() {
  const [rows, setRows] = useState([]);
  const [selected, setSelected] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api("/api/chat/history")
      .then((data) => {
        setRows(data);
        setSelected(data[0] || null);
      })
      .catch((err) => setError(err.message));
  }, []);

  return (
    <div>
      <h1 className="text-2xl font-semibold">History</h1>
      <p className="mt-1 text-sm text-zinc-400">Only your conversations are listed.</p>
      {error && <p className="mt-3 text-sm text-rose-300">{error}</p>}
      {rows.length === 0 && !error && <p className="mt-6 text-sm text-zinc-500">No conversations yet.</p>}
      <div className="mt-6 grid gap-4 md:grid-cols-[240px_1fr]">
        <ul className="space-y-2">
          {rows.map((row) => (
            <li key={row.id}>
              <button
                className={`w-full rounded-lg px-3 py-2 text-left text-sm ${selected?.id === row.id ? "bg-indigo-500" : "bg-zinc-900"}`}
                type="button"
                onClick={() => setSelected(row)}
              >
                {row.title}
              </button>
            </li>
          ))}
        </ul>
        {selected && (
          <div className="space-y-3">
            {selected.messages.map((message, index) => (
              <article key={`${message.created_at}-${index}`} className="rounded-xl border border-zinc-800 p-4">
                <p className="text-xs uppercase text-zinc-500">{message.role}</p>
                <p className="mt-2 whitespace-pre-wrap text-sm">{message.content}</p>
                {message.citations?.length > 0 && (
                  <ul className="mt-2 text-xs text-zinc-400">
                    {message.citations.map((citation) => (
                      <li key={citation.chunk_id}>{citation.document_name} · page {citation.page_start}</li>
                    ))}
                  </ul>
                )}
                {message.latency_ms != null && (
                  <p className="mt-2 text-xs text-zinc-500">
                    {message.latency_ms} ms
                    {message.token_usage ? ` · ${message.token_usage.total_tokens} tokens` : ""}
                  </p>
                )}
              </article>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
