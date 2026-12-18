import { useState } from "react";
import { api, setToken } from "../api";
import { DEPARTMENTS } from "../departments";

export default function Login({ onSuccess }) {
  const [mode, setMode] = useState("login");
  const [email, setEmail] = useState("");
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [department, setDepartment] = useState("HR");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    try {
      if (mode === "login") {
        const result = await api("/api/auth/login", { method: "POST", json: { email, password } });
        setToken(result.access_token);
        onSuccess(result.user);
      } else {
        const result = await api("/api/auth/register", {
          method: "POST",
          json: { email, password, name, department },
        });
        setNotice(result.message || "Your account is waiting for an admin to approve it.");
        setMode("login");
        setPassword("");
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mx-auto flex min-h-screen max-w-md flex-col justify-center px-4">
      <div className="panel p-6">
        <div className="flex items-center gap-3">
          <span className="grid h-10 w-10 place-items-center rounded-xl bg-[#6d5efc] text-lg font-semibold">K</span>
          <div>
            <h1 className="text-xl font-semibold">KnowFlow</h1>
            <p className="text-sm text-[var(--muted)]">Sign in to search company knowledge.</p>
          </div>
        </div>
        <form className="mt-6 space-y-4" onSubmit={submit}>
          {mode === "request" && (
            <>
              <label className="block text-sm text-[var(--muted)]">
                Name
                <input className="field mt-1" value={name} onChange={(event) => setName(event.target.value)} required />
              </label>
              <label className="block text-sm text-[var(--muted)]">
                Department
                <select className="field mt-1" value={department} onChange={(event) => setDepartment(event.target.value)} required>
                  {DEPARTMENTS.map((item) => (
                    <option key={item} value={item}>{item}</option>
                  ))}
                </select>
              </label>
            </>
          )}
          <label className="block text-sm text-[var(--muted)]">
            Email
            <input className="field mt-1" type="email" value={email} onChange={(event) => setEmail(event.target.value)} required />
          </label>
          <label className="block text-sm text-[var(--muted)]">
            Password
            <input className="field mt-1" type="password" value={password} onChange={(event) => setPassword(event.target.value)} required />
          </label>
          {notice && <p className="text-sm text-emerald-300">{notice}</p>}
          {error && <p className="text-sm text-rose-300">{error}</p>}
          <button className="w-full rounded-xl bg-[#6d5efc] px-4 py-2.5 font-medium disabled:opacity-60" disabled={busy} type="submit">
            {busy ? "Working…" : mode === "login" ? "Sign in" : "Request access"}
          </button>
        </form>
        <button
          className="mt-4 text-left text-sm text-[#b7b0ff]"
          type="button"
          onClick={() => {
            setMode(mode === "login" ? "request" : "login");
            setError("");
          }}
        >
          {mode === "login" ? "Need an employee account? Request access." : "I already have an account."}
        </button>
      </div>
    </div>
  );
}
