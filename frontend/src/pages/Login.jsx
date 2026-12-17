import { useState } from "react";
import { api, setToken } from "../api";

export default function Login({ onSuccess }) {
  const [mode, setMode] = useState("login");
  const [email, setEmail] = useState("");
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [department, setDepartment] = useState("General");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const path = mode === "login" ? "/api/auth/login" : "/api/auth/register";
      const payload = { email, password };
      if (mode === "setup") {
        payload.name = name;
        payload.department = department;
      }
      const result = await api(path, { method: "POST", json: payload });
      setToken(result.access_token);
      onSuccess(result.user);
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
          {mode === "setup" && (
            <>
              <label className="block text-sm text-[var(--muted)]">
                Name
                <input className="field mt-1" value={name} onChange={(event) => setName(event.target.value)} required />
              </label>
              <label className="block text-sm text-[var(--muted)]">
                Department
                <input className="field mt-1" value={department} onChange={(event) => setDepartment(event.target.value)} required />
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
          {error && <p className="text-sm text-rose-300">{error}</p>}
          <button className="w-full rounded-xl bg-[#6d5efc] px-4 py-2.5 font-medium disabled:opacity-60" disabled={busy} type="submit">
            {busy ? "Working…" : mode === "login" ? "Sign in" : "Create admin"}
          </button>
        </form>
        <button
          className="mt-4 text-left text-sm text-[#b7b0ff]"
          type="button"
          onClick={() => {
            setMode(mode === "login" ? "setup" : "login");
            setError("");
          }}
        >
          {mode === "login" ? "First time on this server? Create the admin account." : "I already have an account."}
        </button>
      </div>
    </div>
  );
}
