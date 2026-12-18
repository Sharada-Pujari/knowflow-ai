import { useEffect, useRef, useState } from "react";
import { Link, useOutletContext } from "react-router-dom";
import { api } from "../api";
import { Avatar, Icon } from "../components/Shell";
import { DEPARTMENTS } from "../departments";

const suggestions = [
  ["What is our remote work policy?", "home"],
  ["How many weeks of parental leave are employees entitled to?", "file"],
  ["What is total revenue?", "chart"],
  ["Which product has the highest revenue?", "box"],
];

const sourceTypes = [
  ["Policies", "#8b7cff"],
  ["Docs", "#60a5fa"],
  ["Sheets", "#34d399"],
  ["Text", "#f5c16c"],
];

export default function Ask() {
  const { user } = useOutletContext();
  const fileRef = useRef(null);
  const [message, setMessage] = useState("");
  const [conversationId, setConversationId] = useState(null);
  const [turns, setTurns] = useState([]);
  const [focus, setFocus] = useState("All departments");
  const [source, setSource] = useState("All sources");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState(false);
  const threadRef = useRef(null);

  const latest = turns[turns.length - 1];

  useEffect(() => {
    threadRef.current?.scrollIntoView({ block: "nearest" });
  }, [turns]);

  async function ask(text) {
    const question = (text || message).trim();
    if (!question) return;
    const id = crypto.randomUUID();
    const askedAt = new Date().toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
    setBusy(true);
    setError("");
    setMessage("");
    setTurns((current) => [...current, { id, question, askedAt, answer: "", pending: true, citations: [] }]);
    const prefix = [
      focus !== "All departments" ? `Focus on the ${focus} department.` : "",
      source === "Sheets" ? "Use the uploaded sales spreadsheet." : "",
      source === "Policies" || source === "Docs" || source === "Text" ? "Use the company documents." : "",
    ].filter(Boolean).join(" ");
    try {
      const result = await api("/api/chat", {
        method: "POST",
        json: {
          message: prefix ? `${prefix} ${question}` : question,
          conversation_id: conversationId,
        },
      });
      setConversationId(result.conversation_id);
      setTurns((current) => current.map((turn) => (turn.id === id ? { ...turn, pending: false, ...result } : turn)));
    } catch (err) {
      const citations = Array.isArray(err.detail?.citations) ? err.detail.citations : [];
      const quoted = matchingSentences(question, citations.map((item) => item.excerpt).filter(Boolean));
      const answer = err.status === 503
        ? (quoted
          ? quoted
          : "No language model is connected, so I can't write an answer yet.")
        : err.message;
      setTurns((current) => current.map((turn) => (
        turn.id === id ? { ...turn, pending: false, answer, citations, needsModel: err.status === 503, abstained: false } : turn
      )));
    } finally {
      setBusy(false);
    }
  }

  async function attach(event) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (!file) return;
    setNotice("");
    setError("");
    const body = new FormData();
    body.set("file", file);
    body.set("department", user.department || "General");
    body.set("access_level", "internal");
    try {
      const created = await api("/api/documents/upload", { method: "POST", body });
      setNotice(`${created.filename} is in the library.`);
    } catch (err) {
      setError(err.message);
    }
  }

  async function copyAnswer() {
    if (!latest?.answer) return;
    await navigator.clipboard.writeText(latest.answer);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  }

  return (
    <div>
      <form
        className="rounded-2xl border border-[#6d5efc]/50 bg-[#10162a] p-3 shadow-[0_0_0_4px_rgba(109,94,252,0.08)]"
        onSubmit={(event) => {
          event.preventDefault();
          ask();
        }}
      >
        <textarea
          className="min-h-16 w-full resize-none bg-transparent px-2 py-2 text-[15px] outline-none placeholder:text-[#7f8bab]"
          placeholder="Ask a question about company knowledge..."
          value={message}
          onChange={(event) => setMessage(event.target.value)}
        />
        <div className="mt-2 flex flex-wrap items-center gap-2">
          <select className="rounded-lg border border-[var(--line)] bg-[#0d1324] px-3 py-1.5 text-sm" value={focus} onChange={(event) => setFocus(event.target.value)}>
            {["All departments", ...(DEPARTMENTS.includes(user.department) ? [] : [user.department || "General"]), ...DEPARTMENTS].filter((value, index, list) => list.indexOf(value) === index).map((value) => (
              <option key={value}>{value}</option>
            ))}
          </select>
          {user.role === "admin" && (
            <button className="rounded-lg border border-[var(--line)] px-3 py-1.5 text-sm text-[#d5def5]" type="button" onClick={() => fileRef.current?.click()}>
              Attach
            </button>
          )}
          <input ref={fileRef} className="hidden" type="file" accept=".pdf,.docx,.txt" onChange={attach} />
          <button className="ml-auto inline-flex items-center gap-2 rounded-xl bg-[#6d5efc] px-4 py-2 text-sm font-medium text-white disabled:opacity-60" disabled={busy} type="submit">
            <Icon name="spark" />
            {busy ? "Working…" : "Ask AI"}
          </button>
        </div>
      </form>
      {error && <p className="mt-3 text-sm text-rose-300">{error}</p>}
      {notice && <p className="mt-3 text-sm text-emerald-300">{notice}</p>}

      {latest && (
        <div ref={threadRef} className="ask-result-grid mt-4 grid gap-4 xl:grid-cols-[minmax(0,1fr)_320px]">
          <div className="space-y-4">
            <article className="panel p-5">
              <div className="flex items-start gap-3">
                <Avatar name={user.name} />
                <div>
                  <p className="font-medium">{latest.question}</p>
                  <p className="text-xs text-[var(--muted)]">Today · {latest.askedAt}</p>
                </div>
              </div>
              <div className="mt-5 flex items-center gap-3">
                <span className="grid h-8 w-8 place-items-center rounded-full bg-[#243056] text-[#b7b0ff]">
                  <Icon name="spark" />
                </span>
                <div>
                  <p className="text-sm font-medium">KnowFlow answer</p>
                  <p className="text-xs text-[var(--muted)]">{latencyLabel(latest.latency_ms)}</p>
                </div>
                <span className={`ml-auto rounded-full px-2 py-1 text-xs ${latest.pending || latest.needsModel || latest.abstained ? "bg-amber-500/15 text-amber-200" : "bg-emerald-500/15 text-emerald-200"}`}>
                  {evidenceLabel(latest)}
                </span>
              </div>
              <p className="mt-4 whitespace-pre-wrap text-[15px] leading-7 text-[#e7ecff]">
                {latest.pending ? "Looking through your documents…" : compactAnswer(latest.answer)}
              </p>
              {keyPoints(latest).length > 0 && (
                <div className="mt-4">
                  <p className="text-sm font-medium">Key points</p>
                  <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-[#d5def5]">
                    {keyPoints(latest).map((point) => <li key={point}>{point}</li>)}
                  </ul>
                </div>
              )}
              {latest.citations?.length > 0 && (
                <div className="mt-4">
                  <p className="text-sm font-medium">Related documents</p>
                  <ul className="mt-2 space-y-1 text-sm text-[#c9bfff]">
                    {[...new Set(latest.citations.map((item) => item.document_name))].map((name) => <li key={name}>{name}</li>)}
                  </ul>
                </div>
              )}
              {latest.analytics && <Bars title="Monthly revenue" rows={latest.analytics.monthly_trend} labelKey="month" valueKey="revenue" />}
              <div className="mt-5 flex gap-2 border-t border-[var(--line)] pt-4 text-sm">
                <button className="rounded-lg border border-[var(--line)] px-3 py-1.5" type="button" onClick={copyAnswer}>
                  {copied ? "Copied" : "Copy"}
                </button>
                <span className="rounded-lg border border-[var(--line)] px-3 py-1.5 text-[var(--muted)]">
                  {(latest.trace || []).join(" · ")}
                </span>
              </div>
            </article>

            <div>
              <p className="text-sm text-[var(--muted)]">Follow-up questions</p>
              <div className="mt-2 flex flex-wrap gap-2">
                {followUps(latest.question).map((item) => (
                  <button key={item} className="rounded-xl border border-[var(--line)] bg-[#12182c] px-3 py-2 text-sm" type="button" onClick={() => ask(item)}>
                    {item}
                  </button>
                ))}
              </div>
            </div>
          </div>

          <aside className="self-start space-y-3 xl:sticky xl:top-0">
            <div className="grid grid-cols-3 gap-2">
              <Stat label="Response" value={latencyLabel(latest.latency_ms)} />
              <Stat label="Sources" value={String(latest.citations?.length || 0)} />
              <Stat label="Evidence" value={latest.pending ? "…" : latest.needsModel ? "Quote" : latest.abstained ? "None" : latest.citations?.length ? "Cited" : "Calc"} />
            </div>
            <div className="panel h-fit max-h-[min(70vh,40rem)] overflow-y-auto p-4">
              <div className="flex items-center justify-between">
                <p className="font-medium">Sources</p>
                <span className="text-xs text-[var(--muted)]">{latest.citations?.length || 0} used</span>
              </div>
              {(!latest.citations || latest.citations.length === 0) && (
                <p className="mt-3 text-sm text-[var(--muted)]">No document was cited for this answer.</p>
              )}
              <ol className="mt-3 space-y-3">
                {(latest.citations || []).map((citation, index) => (
                  <li key={citation.chunk_id} className="rounded-xl border border-[var(--line)] bg-[#0e1528] p-3">
                    <p className="text-sm font-medium">
                      <span className="mr-2 text-[var(--muted)]">{index + 1}</span>
                      {citation.document_name}
                    </p>
                    <p className="mt-1 text-xs text-[var(--muted)]">Page {citation.page_start}</p>
                    <p className="mt-2 text-sm text-[#d5def5]">{citation.excerpt}</p>
                  </li>
                ))}
              </ol>
            </div>
          </aside>
        </div>
      )}

      <div className="mt-4 flex flex-wrap items-center gap-2">
        {sourceTypes.map(([label, color]) => (
          <button
            key={label}
            className={`inline-flex items-center gap-2 rounded-full border px-3 py-1.5 text-sm ${source === label ? "border-[#6d5efc] bg-[#6d5efc]/15" : "border-[var(--line)] bg-[#12182c]"}`}
            type="button"
            onClick={() => setSource(source === label ? "All sources" : label)}
          >
            <span className="h-2.5 w-2.5 rounded-full" style={{ background: color }} />
            {label}
          </button>
        ))}
        <Link className="ml-auto text-sm text-[var(--muted)]" to="/documents">Manage sources</Link>
      </div>

      {!latest && <p className="mt-5 text-sm text-[var(--muted)]">Suggested questions</p>}
      {!latest && <div className="mt-2 grid gap-2 md:grid-cols-2 xl:grid-cols-4">
        {suggestions.map(([text, icon]) => (
          <button key={text} className="rounded-xl border border-[var(--line)] bg-[#12182c] px-3 py-3 text-left text-sm text-[#d5def5] hover:border-[#6d5efc]/60" type="button" onClick={() => ask(text)}>
            <span className="mb-2 grid h-7 w-7 place-items-center rounded-lg bg-[#1c2542] text-[#b7b0ff]">
              <Mini icon={icon} />
            </span>
            {text}
          </button>
        ))}
      </div>}

      <div className="mt-4 flex flex-wrap items-center gap-2 text-sm">
        <span className="rounded-lg border border-[var(--line)] bg-[#12182c] px-3 py-1.5">Department · {focus}</span>
        <span className="rounded-lg border border-[var(--line)] bg-[#12182c] px-3 py-1.5">Sources · {source}</span>
        {(focus !== "All departments" || source !== "All sources") && (
          <button className="text-[var(--muted)]" type="button" onClick={() => { setFocus("All departments"); setSource("All sources"); }}>
            Clear filters
          </button>
        )}
      </div>
    </div>
  );
}

function compactAnswer(answer) {
  return String(answer || "").replace(/\n{3,}/g, "\n\n").trim();
}

function matchingSentences(question, excerpts) {
  const tokens = question.toLowerCase().split(/[^a-z0-9]+/).filter((token) => token.length > 3);
  const sentences = excerpts.join(" ").split(/(?<=\.)\s+/).map((sentence) => sentence.trim()).filter(Boolean);
  const hits = sentences.filter((sentence) => tokens.some((token) => sentence.toLowerCase().includes(token)));
  return (hits.length ? hits : sentences).slice(0, 2).join(" ");
}

function followUps(question) {
  const text = question.toLowerCase();
  if (text.includes("revenue") || text.includes("product")) {
    return ["What is the average order value?", "Which month had the highest revenue?", "Are any orders unusual?"];
  }
  if (text.includes("leave") || text.includes("remote") || text.includes("policy")) {
    return ["What are the core hours for remote work?", "How much notice does parental leave need?", "How many remote days are allowed?"];
  }
  return ["What is our remote work policy?", "What is total revenue?", "How many weeks of parental leave are employees entitled to?"];
}

function keyPoints(turn) {
  if (!turn?.answer || turn.abstained) return [];
  const parts = turn.answer.split(/(?<=\.)\s+/).map((part) => part.trim()).filter((part) => part.length > 24);
  return parts.length > 1 ? parts.slice(0, 4) : [];
}

function evidenceLabel(turn) {
  if (turn.pending) return "Working";
  if (turn.needsModel) return "Quoted from file";
  if (turn.abstained) return "Not enough evidence";
  if (turn.citations?.length) return "Cited from documents";
  return "Calculated";
}

function latencyLabel(ms) {
  if (ms == null) return "—";
  if (ms < 1000) return `${ms} ms`;
  return `${(ms / 1000).toFixed(1)} s`;
}

function Stat({ label, value }) {
  return (
    <div className="panel px-2 py-3 text-center">
      <p className="text-lg font-semibold">{value}</p>
      <p className="text-[11px] uppercase tracking-wide text-[var(--muted)]">{label}</p>
    </div>
  );
}

function Mini({ icon }) {
  const common = { width: 14, height: 14, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 1.8 };
  if (icon === "home") return <svg {...common}><path d="M4 11l8-7 8 7v8H4z" /></svg>;
  if (icon === "chart") return <svg {...common}><path d="M4 19h16M7 16V9M12 16V5M17 16v-6" /></svg>;
  if (icon === "box") return <svg {...common}><path d="M4 8l8-4 8 4-8 4-8-4zM4 8v8l8 4 8-4V8" /></svg>;
  return <svg {...common}><path d="M7 3h8l4 4v14H7z" /></svg>;
}

export function Bars({ title, rows, labelKey, valueKey }) {
  if (!rows?.length) return null;
  const max = Math.max(...rows.map((row) => Number(row[valueKey]) || 0), 1);
  return (
    <div className="mt-4">
      <p className="text-sm text-[var(--muted)]">{title}</p>
      <div className="mt-2 space-y-2">
        {rows.map((row) => (
          <div key={row[labelKey]} className="grid grid-cols-[90px_1fr_80px] items-center gap-2 text-sm">
            <span className="truncate text-[var(--muted)]">{row[labelKey]}</span>
            <div className="h-2 rounded bg-[#243056]">
              <div className="h-2 rounded bg-[#6d5efc]" style={{ width: `${(Number(row[valueKey]) / max) * 100}%` }} />
            </div>
            <span className="text-right">{row[valueKey]}</span>
          </div>
        ))}
      </div>
    </div>
  );
}
