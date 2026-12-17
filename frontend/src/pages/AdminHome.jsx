import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";

export default function AdminHome() {
  const [counts, setCounts] = useState(null);
  const [people, setPeople] = useState([]);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([api("/api/dashboard"), api("/api/auth/users")])
      .then(([dashboard, users]) => {
        setCounts(dashboard);
        setPeople(users);
      })
      .catch((err) => setError(err.message));
  }, []);

  const employees = people.filter((person) => person.role !== "admin" && person.status !== "pending" && person.status !== "rejected");
  const waiting = people.filter((person) => person.status === "pending");

  return (
    <div className="space-y-4">
      {error && <p className="text-sm text-rose-300">{error}</p>}
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <Card label="Documents" value={counts ? counts.documents : "—"} />
        <Card label="Employees" value={people.length ? employees.length : "—"} />
        <Card label="Waiting to join" value={people.length ? waiting.length : "—"} />
        <Card label="File approvals" value={counts ? counts.pending_approvals : "—"} />
        <Card label="Your chats" value={counts ? counts.conversations : "—"} />
      </div>
      <div className="grid gap-3 md:grid-cols-3">
        <Link className="panel p-4 hover:border-[#6d5efc]" to="/documents">
          <p className="font-medium">Upload documents</p>
          <p className="mt-1 text-sm text-[var(--muted)]">Only an admin adds files employees can search.</p>
        </Link>
        <Link className="panel p-4 hover:border-[#6d5efc]" to="/people">
          <p className="font-medium">Manage employees</p>
          <p className="mt-1 text-sm text-[var(--muted)]">Approve requests before someone can sign in.</p>
        </Link>
        <Link className="panel p-4 hover:border-[#6d5efc]" to="/analytics">
          <p className="font-medium">Sales sheets</p>
          <p className="mt-1 text-sm text-[var(--muted)]">Upload a spreadsheet. Numbers are calculated, not guessed.</p>
        </Link>
      </div>
    </div>
  );
}

function Card({ label, value }) {
  return (
    <div className="panel px-4 py-3">
      <p className="text-xs uppercase tracking-wide text-[var(--muted)]">{label}</p>
      <p className="mt-1 text-2xl">{value}</p>
    </div>
  );
}
