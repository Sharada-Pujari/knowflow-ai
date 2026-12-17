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
      <h1 className="text-3xl font-semibold">KnowFlow</h1>
      <p className="mt-2 text-zinc-400">Sign in to ask about company documents and sales numbers.</p>
      <form className="mt-8 space-y-4" onSubmit={submit}>
        {mode === "setup" && (
          <>
            <label className="block text-sm">
              Name
              <input className="mt-1 w-full rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-2" value={name} onChange={(event) => setName(event.target.value)} required />
            </label>
            <label className="block text-sm">
              Department
              <input className="mt-1 w-full rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-2" value={department} onChange={(event) => setDepartment(event.target.value)} required />
            </label>
          </>
        )}
        <label className="block text-sm">
          Email
          <input className="mt-1 w-full rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-2" type="email" value={email} onChange={(event) => setEmail(event.target.value)} required />
        </label>
        <label className="block text-sm">
          Password
          <input className="mt-1 w-full rounded-lg border border-zinc-700 bg-zinc-900 px-3 py-2" type="password" value={password} onChange={(event) => setPassword(event.target.value)} required />
        </label>
        {error && <p className="text-sm text-rose-300">{error}</p>}
        <button className="w-full rounded-lg bg-indigo-500 px-4 py-2 font-medium disabled:opacity-60" disabled={busy} type="submit">
          {busy ? "Working…" : mode === "login" ? "Sign in" : "Create admin"}
        </button>
      </form>
      <button
        className="mt-4 text-left text-sm text-indigo-300"
        type="button"
        onClick={() => {
          setMode(mode === "login" ? "setup" : "login");
          setError("");
        }}
      >
        {mode === "login" ? "First time on this server? Create the admin account." : "I already have an account."}
      </button>
    </div>
  );
}
