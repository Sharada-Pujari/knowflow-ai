import { useEffect, useState } from "react";
import { api } from "../api";

const suggestions = [
  "How many weeks of parental leave are employees entitled to?",
  "What is total revenue?",
  "What is the weather on Mars this weekend?",
];

export default function Ask() {
  const [counts, setCounts] = useState(null);
  const [message, setMessage] = useState("");
  const [conversationId, setConversationId] = useState(null);
  const [turns, setTurns] = useState([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api("/api/dashboard").then(setCounts).catch(() => setCounts(null));
  }, []);

  async function ask(text) {
    const question = (text || message).trim();
    if (!question) return;
    setBusy(true);
    setError("");
    setMessage("");
    try {
      const result = await api("/api/chat", {
        method: "POST",
        json: { message: question, conversation_id: conversationId },
      });
      setConversationId(result.conversation_id);
      setTurns((current) => [...current, { question, ...result }]);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      <h1 className="text-2xl font-semibold">Ask</h1>
      <p className="mt-1 text-sm text-zinc-400">Answers come from your documents, or from calculated sales figures.</p>
      {counts && (
        <div className="mt-4 grid grid-cols-2 gap-3 md:grid-cols-4">
          {[
            ["Documents", counts.documents],
            ["Datasets", counts.datasets],
            ["Chats", counts.conversations],
            ["Approvals", counts.pending_approvals],
          ].map(([label, value]) => (
            <div key={label} className="rounded-xl border border-zinc-800 bg-zinc-900 px-4 py-3">
              <p className="text-xs uppercase tracking-wide text-zinc-500">{label}</p>
              <p className="mt-1 text-2xl">{value}</p>
            </div>
          ))}
        </div>
      )}

      <form
        className="mt-6 flex flex-col gap-3 rounded-2xl border border-zinc-800 bg-zinc-900 p-4 md:flex-row"
        onSubmit={(event) => {
          event.preventDefault();
          ask();
        }}
      >
        <textarea
          className="min-h-20 flex-1 resize-y bg-transparent outline-none"
          placeholder="Ask about a policy or a sales number"
          value={message}
          onChange={(event) => setMessage(event.target.value)}
        />
        <button className="rounded-lg bg-indigo-500 px-4 py-2 font-medium disabled:opacity-60" disabled={busy} type="submit">
          {busy ? "Working…" : "Ask"}
        </button>
      </form>
      <div className="mt-3 flex flex-wrap gap-2">
        {suggestions.map((item) => (
          <button key={item} className="rounded-full border border-zinc-700 px-3 py-1 text-sm text-zinc-300" type="button" onClick={() => ask(item)}>
            {item}
          </button>
        ))}
      </div>
      {error && <p className="mt-4 text-sm text-rose-300">{error}</p>}

      <div className="mt-6 space-y-4">
        {turns.map((turn, index) => (
          <article key={`${turn.conversation_id}-${index}`} className="rounded-2xl border border-zinc-800 bg-zinc-900 p-4">
            <p className="text-sm text-zinc-400">{turn.question}</p>
            <p className="mt-3 whitespace-pre-wrap">{turn.answer}</p>
            <div className="mt-3 flex flex-wrap gap-2 text-xs text-zinc-400">
              {(turn.trace || []).map((step) => (
                <span key={step} className="rounded-full bg-zinc-800 px-2 py-1">{step}</span>
              ))}
              <span>{turn.latency_ms} ms</span>
              {turn.token_usage && <span>{turn.token_usage.total_tokens} tokens</span>}
              {turn.abstained && <span>Not enough evidence</span>}
            </div>
            {turn.citations?.length > 0 && (
              <div className="mt-4 space-y-2">
                {turn.citations.map((citation) => (
                  <details key={citation.chunk_id} className="rounded-lg border border-zinc-800 px-3 py-2">
                    <summary className="cursor-pointer text-sm">
                      {citation.document_name} · page {citation.page_start}
                    </summary>
                    <p className="mt-2 text-sm text-zinc-300">{citation.excerpt}</p>
                  </details>
                ))}
              </div>
            )}
            {turn.analytics && <Bars title="Monthly revenue" rows={turn.analytics.monthly_trend} labelKey="month" valueKey="revenue" />}
          </article>
        ))}
      </div>
    </div>
  );
}

export function Bars({ title, rows, labelKey, valueKey }) {
  if (!rows?.length) return null;
  const max = Math.max(...rows.map((row) => Number(row[valueKey]) || 0), 1);
  return (
    <div className="mt-4">
      <p className="text-sm text-zinc-400">{title}</p>
      <div className="mt-2 space-y-2">
        {rows.map((row) => (
          <div key={row[labelKey]} className="grid grid-cols-[90px_1fr_80px] items-center gap-2 text-sm">
            <span className="truncate text-zinc-400">{row[labelKey]}</span>
            <div className="h-2 rounded bg-zinc-800">
              <div className="h-2 rounded bg-indigo-500" style={{ width: `${(Number(row[valueKey]) / max) * 100}%` }} />
            </div>
            <span className="text-right">{row[valueKey]}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
