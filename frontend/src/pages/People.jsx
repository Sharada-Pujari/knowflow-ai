import { useEffect, useState } from "react";
import { api } from "../api";
import { DEPARTMENTS } from "../departments";

export default function People() {
  const [people, setPeople] = useState([]);
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [department, setDepartment] = useState("HR");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const [choices, setChoices] = useState({});

  function chosenDepartment(person) {
    return choices[person.id] || (DEPARTMENTS.includes(person.department) ? person.department : "General");
  }

  async function load() {
    setPeople(await api("/api/auth/users"));
  }

  useEffect(() => {
    load().catch((err) => setError(err.message));
  }, []);

  async function decide(person, action) {
    setError("");
    setNotice("");
    try {
      const json = action === "approve" ? { department: chosenDepartment(person) } : undefined;
      await api(`/api/auth/users/${person.id}/${action}`, { method: "POST", json });
      setNotice(action === "approve" ? `${person.name} can sign in.` : `${person.name} was declined.`);
      await load();
    } catch (err) {
      setError(err.message);
    }
  }

  async function createAccount(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await api("/api/auth/register", {
        method: "POST",
        json: { name, email, password, department, role: "employee" },
      });
      setNotice(`${name} can sign in now.`);
      setName("");
      setEmail("");
      setPassword("");
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="space-y-4">
      <form className="panel grid gap-3 p-4 md:grid-cols-2" onSubmit={createAccount}>
        <input className="field" placeholder="Name" value={name} onChange={(event) => setName(event.target.value)} required />
        <input className="field" type="email" placeholder="Email" value={email} onChange={(event) => setEmail(event.target.value)} required />
        <input className="field" type="password" placeholder="Password, at least 8 characters" value={password} onChange={(event) => setPassword(event.target.value)} required />
        <select className="field" aria-label="Department" value={department} onChange={(event) => setDepartment(event.target.value)} required>
          {DEPARTMENTS.map((item) => (
            <option key={item} value={item}>{item}</option>
          ))}
        </select>
        <button className="rounded-xl bg-[#6d5efc] px-4 py-2 md:col-span-2 disabled:opacity-60" disabled={busy} type="submit">
          {busy ? "Creating…" : "Add an employee who can sign in now"}
        </button>
      </form>
      {error && <p className="text-sm text-rose-300">{error}</p>}
      {notice && <p className="text-sm text-emerald-300">{notice}</p>}
      <ul className="panel divide-y divide-[var(--line)]">
        {people.map((person) => (
          <li key={person.id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
            <div>
              <p>{person.name}</p>
              <p className="text-sm text-[var(--muted)]">{person.email}</p>
            </div>
            <div className="flex items-center gap-2">
              <p className="text-sm text-[#c9bfff]">
                {person.status === "pending" ? "Waiting" : person.status === "rejected" ? "Declined" : person.role} · {person.department}
              </p>
              {person.role !== "admin" && person.status !== "active" && (
                <>
                  <select
                    className="rounded-lg border border-[var(--line)] bg-[#0d1324] px-3 py-1.5 text-sm"
                    aria-label={`Department for ${person.name}`}
                    value={chosenDepartment(person)}
                    onChange={(event) => setChoices((current) => ({ ...current, [person.id]: event.target.value }))}
                  >
                    {DEPARTMENTS.map((item) => (
                      <option key={item} value={item}>{item}</option>
                    ))}
                  </select>
                  <button className="rounded-lg bg-[#6d5efc] px-3 py-1.5 text-sm" type="button" onClick={() => decide(person, "approve")}>
                    Approve
                  </button>
                  {person.status !== "rejected" && (
                    <button className="rounded-lg border border-[var(--line)] px-3 py-1.5 text-sm" type="button" onClick={() => decide(person, "reject")}>
                      Decline
                    </button>
                  )}
                </>
              )}
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
