import { useEffect, useState } from "react";
import { api } from "../api";
import { DEPARTMENTS } from "../departments";

export default function Documents({ user }) {
  const [documents, setDocuments] = useState([]);
  const [people, setPeople] = useState([]);
  const [approvals, setApprovals] = useState([]);
  const [department, setDepartment] = useState(user.department || "General");
  const [accessLevel, setAccessLevel] = useState("internal");
  const [file, setFile] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [grantEmail, setGrantEmail] = useState({});
  const [grants, setGrants] = useState({});

  async function load() {
    const rows = await api("/api/documents");
    setDocuments(rows);
    if (user.role === "admin") {
      setApprovals(await api("/api/approvals"));
      const users = await api("/api/auth/users");
      setPeople(users.filter((person) => person.role !== "admin" && person.status === "active"));
      const privateDocs = rows.filter((document) => document.access_level === "private");
      const next = {};
      await Promise.all(
        privateDocs.map(async (document) => {
          next[document.id] = await api(`/api/documents/${document.id}/grants`);
        }),
      );
      setGrants(next);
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
      await api(`/api/documents/${documentId}`, { method: "DELETE" });
      setNotice("Delete is waiting for an admin to approve it.");
      if (user.role === "admin") await load();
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

  async function grantAccess(documentId) {
    const email = (grantEmail[documentId] || "").trim();
    if (!email) return;
    setError("");
    try {
      await api(`/api/documents/${documentId}/grants`, { method: "POST", json: { email } });
      setNotice(`Granted private access to ${email}.`);
      setGrantEmail((current) => ({ ...current, [documentId]: "" }));
      await load();
    } catch (err) {
      setError(err.message);
    }
  }

  async function revokeAccess(documentId, userId, email) {
    setError("");
    try {
      await api(`/api/documents/${documentId}/grants/${userId}`, { method: "DELETE" });
      setNotice(`Revoked private access from ${email || "that user"}.`);
      await load();
    } catch (err) {
      setError(err.message);
    }
  }

  const pending = approvals.filter((item) => item.status === "pending");

  return (
    <div>
      <form className="panel grid gap-3 p-4 md:grid-cols-4" onSubmit={upload}>
        <input className="field md:col-span-2 text-sm file:mr-3 file:rounded-md file:border-0 file:bg-[#243056] file:px-3 file:py-1 file:text-sm file:text-white" type="file" accept=".pdf,.docx,.txt" onChange={(event) => setFile(event.target.files?.[0] || null)} required />
        <select className="field" aria-label="Department" value={DEPARTMENTS.includes(department) ? department : "General"} onChange={(event) => setDepartment(event.target.value)}>
          {DEPARTMENTS.map((item) => (
            <option key={item} value={item}>{item}</option>
          ))}
        </select>
        <select className="field" value={accessLevel} onChange={(event) => setAccessLevel(event.target.value)}>
          <option value="internal">internal</option>
          <option value="restricted">department restricted</option>
          {user.role === "admin" && <option value="private">private</option>}
        </select>
        <button className="rounded-xl bg-[#6d5efc] px-4 py-2 md:col-span-4 disabled:opacity-60" disabled={busy} type="submit">
          {busy ? "Uploading…" : "Upload"}
        </button>
      </form>
      {error && <p className="mt-3 text-sm text-rose-300">{error}</p>}
      {notice && <p className="mt-3 text-sm text-emerald-300">{notice}</p>}

      <ul className="panel mt-5 divide-y divide-[var(--line)]">
        {documents.length === 0 && <li className="px-4 py-6 text-sm text-[var(--muted)]">No documents yet. Try sample_data/hr_policy.txt.</li>}
        {documents.map((document) => (
          <li key={document.id} className="space-y-3 px-4 py-3">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <p>{document.filename}</p>
                <p className="text-sm text-[var(--muted)]">
                  {document.department} · {document.access_level} · {document.chunk_count} chunks · {document.index_status}
                </p>
              </div>
              <button className="text-sm text-rose-300" type="button" onClick={() => requestDelete(document.id)}>
                Request delete
              </button>
            </div>
            {user.role === "admin" && document.access_level === "private" && (
              <div className="rounded-xl border border-[var(--line)] bg-[#0d1324] p-3">
                <p className="text-sm text-[var(--muted)]">Private access is only for people you grant below. Department alone is not enough.</p>
                <div className="mt-2 flex flex-wrap gap-2">
                  <select
                    className="field max-w-xs"
                    aria-label={`Grant access for ${document.filename}`}
                    value={grantEmail[document.id] || ""}
                    onChange={(event) => setGrantEmail((current) => ({ ...current, [document.id]: event.target.value }))}
                  >
                    <option value="">Choose an employee</option>
                    {people.map((person) => (
                      <option key={person.id} value={person.email}>{person.name} · {person.email} · {person.department}</option>
                    ))}
                  </select>
                  <button className="rounded-lg bg-[#6d5efc] px-3 py-1.5 text-sm" type="button" onClick={() => grantAccess(document.id)}>
                    Grant access
                  </button>
                </div>
                <ul className="mt-2 space-y-1">
                  {(grants[document.id] || []).length === 0 && (
                    <li className="text-sm text-[var(--muted)]">No employees have access yet.</li>
                  )}
                  {(grants[document.id] || []).map((grant) => (
                    <li key={grant.user_id} className="flex flex-wrap items-center justify-between gap-2 text-sm">
                      <span>{grant.name} · {grant.email}</span>
                      <button className="text-rose-300" type="button" onClick={() => revokeAccess(document.id, grant.user_id, grant.email)}>
                        Revoke
                      </button>
                    </li>
                  ))}
                </ul>
              </div>
            )}
          </li>
        ))}
      </ul>

      {user.role === "admin" && (
        <section className="mt-8">
          <h2 className="text-lg font-medium">Pending approvals</h2>
          {pending.length === 0 && <p className="mt-2 text-sm text-[var(--muted)]">None waiting.</p>}
          <ul className="mt-3 space-y-2">
            {pending.map((item) => (
              <li key={item.id} className="panel flex flex-wrap items-center justify-between gap-3 px-4 py-3">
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
