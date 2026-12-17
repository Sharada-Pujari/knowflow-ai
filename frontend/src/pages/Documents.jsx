import { useEffect, useState } from "react";
import { api } from "../api";

export default function Documents({ user }) {
  const [documents, setDocuments] = useState([]);
  const [approvals, setApprovals] = useState([]);
  const [department, setDepartment] = useState(user.department || "General");
  const [accessLevel, setAccessLevel] = useState("internal");
  const [file, setFile] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  async function load() {
    const rows = await api("/api/documents");
    setDocuments(rows);
    if (user.role === "admin") {
      setApprovals(await api("/api/approvals"));
    }
  }

  useEffect(() => {
    load().catch((err) => setError(err.message));
  }, []);

  async function upload(event) {
    event.preventDefault();
    if (!file) return;
    setBusy(true);
    setError("");
    setNotice("");
    const body = new FormData();
    body.set("file", file);
    body.set("department", department);
    body.set("access_level", accessLevel);
    try {
      const created = await api("/api/documents/upload", { method: "POST", body });
      setNotice(`Uploaded ${created.filename}. Index status: ${created.index_status}.`);
      setFile(null);
      event.target.reset();
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function requestDelete(documentId) {
    setError("");
    try {
      const pending = await api(`/api/documents/${documentId}`, { method: "DELETE" });
      setNotice("Delete is waiting for an admin to approve it.");
      if (user.role === "admin") await load();
      return pending;
    } catch (err) {
      setError(err.message);
    }
  }

  async function decide(approvalId, action) {
    setError("");
    try {
      await api(`/api/approvals/${approvalId}/${action}`, { method: "POST" });
      await load();
    } catch (err) {
      setError(err.message);
    }
  }

  const pending = approvals.filter((item) => item.status === "pending");

  return (
    <div>
      <h1 className="text-2xl font-semibold">Documents</h1>
      <p className="mt-1 text-sm text-zinc-400">PDF, DOCX, and TXT. Deletes wait for an admin.</p>
      <form className="mt-6 grid gap-3 rounded-2xl border border-zinc-800 bg-zinc-900 p-4 md:grid-cols-4" onSubmit={upload}>
        <input className="md:col-span-2 text-sm" type="file" accept=".pdf,.docx,.txt" onChange={(event) => setFile(event.target.files?.[0] || null)} required />
        <input className="rounded-lg border border-zinc-700 bg-zinc-950 px-3 py-2" value={department} onChange={(event) => setDepartment(event.target.value)} />
        <select className="rounded-lg border border-zinc-700 bg-zinc-950 px-3 py-2" value={accessLevel} onChange={(event) => setAccessLevel(event.target.value)}>
          <option value="internal">internal</option>
          <option value="restricted">restricted</option>
          {user.role === "admin" && <option value="confidential">confidential</option>}
        </select>
        <button className="rounded-lg bg-indigo-500 px-4 py-2 md:col-span-4 disabled:opacity-60" disabled={busy} type="submit">
          {busy ? "Uploading…" : "Upload"}
        </button>
      </form>
      {error && <p className="mt-3 text-sm text-rose-300">{error}</p>}
      {notice && <p className="mt-3 text-sm text-emerald-300">{notice}</p>}

      <ul className="mt-6 divide-y divide-zinc-800 rounded-2xl border border-zinc-800">
        {documents.length === 0 && <li className="px-4 py-6 text-sm text-zinc-500">No documents yet. Try sample_data/hr_policy.txt.</li>}
        {documents.map((document) => (
          <li key={document.id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
            <div>
              <p>{document.filename}</p>
              <p className="text-sm text-zinc-400">
                {document.department} · {document.access_level} · {document.chunk_count} chunks · {document.index_status}
              </p>
            </div>
            <button className="text-sm text-rose-300" type="button" onClick={() => requestDelete(document.id)}>
              Request delete
            </button>
          </li>
        ))}
      </ul>

      {user.role === "admin" && (
        <section className="mt-8">
          <h2 className="text-lg font-medium">Pending approvals</h2>
          {pending.length === 0 && <p className="mt-2 text-sm text-zinc-500">None waiting.</p>}
          <ul className="mt-3 space-y-2">
            {pending.map((item) => (
              <li key={item.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-zinc-800 px-4 py-3">
                <span className="text-sm">{item.action} · {item.resource_id}</span>
                <span className="space-x-3 text-sm">
                  <button className="text-emerald-300" type="button" onClick={() => decide(item.id, "approve")}>Approve</button>
                  <button className="text-rose-300" type="button" onClick={() => decide(item.id, "reject")}>Reject</button>
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
