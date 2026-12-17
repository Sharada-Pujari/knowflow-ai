import { useEffect, useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { api } from "../api";

const adminLinks = [
  { to: "/admin", label: "Control", icon: "chart" },
  { to: "/documents", label: "Documents", icon: "library" },
  { to: "/people", label: "Employees", icon: "people" },
  { to: "/analytics", label: "Sales sheets", icon: "chart" },
  { to: "/", label: "Ask AI", icon: "spark" },
  { to: "/history", label: "Answer History", icon: "clock" },
];

const employeeLinks = [
  { to: "/", label: "Ask AI", icon: "spark" },
  { to: "/history", label: "Answer History", icon: "clock" },
];

const titles = {
  "/admin": ["Admin control", "Approve employees and the files they are allowed to search."],
  "/": ["Ask AI", "Answers come only from documents an admin has uploaded."],
  "/documents": ["Documents", "Upload files and approve deletes. Employees cannot add files."],
  "/people": ["Employees", "Approve a request, or add someone who can sign in right away."],
  "/analytics": ["Sales sheets", "Upload a spreadsheet. The figures are calculated here."],
  "/history": ["Answer History", "Questions from this account, with the sources that were used."],
};

export default function Shell({ user, onLogout }) {
  const location = useLocation();
  const [counts, setCounts] = useState(null);
  const links = user.role === "admin" ? adminLinks : employeeLinks;
  const [title, subtitle] = titles[location.pathname] || titles["/"];

  useEffect(() => {
    const previous = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    return () => {
      document.body.style.overflow = previous;
    };
  }, []);

  useEffect(() => {
    api("/api/dashboard").then(setCounts).catch(() => setCounts(null));
  }, [location.pathname]);

  return (
    <div className="flex h-dvh w-full overflow-hidden">
      <aside className="sidebar-rail flex h-dvh shrink-0 flex-col overflow-hidden border-r border-[var(--line)] bg-[var(--sidebar)]">
          <div className="flex items-center gap-3 px-4 py-5">
            <span className="grid h-9 w-9 shrink-0 place-items-center rounded-xl bg-[#6d5efc] text-white">
              <Icon name="spark" />
            </span>
            <div className="rail-label">
              <p className="text-sm font-semibold leading-tight">KnowFlow</p>
              <p className="text-xs text-[var(--muted)]">{user.role === "admin" ? "Admin" : "Employee"}</p>
            </div>
          </div>

          <div className="mx-3 mb-3 flex items-center gap-2 overflow-hidden rounded-xl border border-[var(--line)] bg-[#10182c] px-3 py-2 text-sm">
            <span className="grid h-6 w-6 shrink-0 place-items-center rounded-md bg-[#243056] text-[10px] font-semibold">
              {initials(user.department || "KF")}
            </span>
            <span className="rail-label">{user.department || "General"}</span>
          </div>

          <nav className="min-h-0 flex-1 space-y-1 overflow-y-auto px-3 pb-3">
            {links.map((link) => (
              <NavLink
                key={link.to}
                to={link.to}
                end={link.to === "/"}
                title={link.label}
                className={({ isActive }) =>
                  `flex items-center gap-3 overflow-hidden rounded-xl px-3 py-2.5 text-sm ${
                    isActive ? "bg-[#3c46d6] text-white" : "text-[#c9d2ea] hover:bg-white/5"
                  }`
                }
              >
                <span className="grid h-4 w-4 shrink-0 place-items-center">
                  <Icon name={link.icon} />
                </span>
                <span className="rail-label">{link.label}</span>
              </NavLink>
            ))}
          </nav>

          <div className="shrink-0 p-3">
            <div className="rail-panel rounded-2xl border border-[var(--line)] bg-[#10182c] p-4">
              <p className="text-sm font-medium">This account</p>
              <div className="mt-3 grid grid-cols-2 gap-2 text-center">
                <div>
                  <p className="text-lg font-semibold">{counts ? counts.documents : "—"}</p>
                  <p className="text-xs text-[var(--muted)]">Documents</p>
                </div>
                <div>
                  <p className="text-lg font-semibold">{counts ? counts.conversations : "—"}</p>
                  <p className="text-xs text-[var(--muted)]">Chats</p>
                </div>
              </div>
            </div>
            <div className="mt-3 flex items-center gap-3 px-1 py-2">
              <Avatar name={user.name} />
              <div className="rail-label min-w-0 flex-1">
                <p className="truncate text-sm">{user.name}</p>
                <p className="truncate text-xs text-[var(--muted)]">{user.role} · {user.department}</p>
              </div>
              <button className="rail-signout h-8 w-8 shrink-0 place-items-center rounded-lg text-[#b7b0ff] hover:bg-white/5" onClick={onLogout} type="button" title="Sign out">
                <SignOutIcon />
                <span className="sr-only">Sign out</span>
              </button>
            </div>
          </div>
        </aside>

      <div className="flex h-dvh min-w-0 flex-1 flex-col">
        <header className="flex shrink-0 items-center justify-between gap-4 border-b border-[var(--line)] px-5 py-4 lg:px-8">
          <div className="min-w-0">
            <h1 className="truncate text-xl font-semibold">{title}</h1>
            <p className="truncate text-sm text-[var(--muted)]">{subtitle}</p>
          </div>
          <div className="flex shrink-0 items-center gap-3 rounded-full border border-[var(--line)] bg-[#12182c] py-1 pr-3 pl-1">
            <Avatar name={user.name} />
            <div className="hidden sm:block">
              <p className="text-sm leading-tight">{user.name}</p>
              <p className="text-xs text-[var(--muted)]">{user.role}</p>
            </div>
          </div>
        </header>
        <main className="min-h-0 flex-1 overflow-y-auto px-4 py-5 lg:px-8 lg:py-6">
          <Outlet context={{ user, counts }} />
        </main>
      </div>
    </div>
  );
}

function SignOutIcon() {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8">
      <path d="M10 7V5H5v14h5v-2" />
      <path d="M10 12h9M16 9l3 3-3 3" />
    </svg>
  );
}

export function Avatar({ name }) {
  return (
    <span className="grid h-8 w-8 place-items-center rounded-full bg-[#5b4dff] text-xs font-semibold text-white">
      {initials(name)}
    </span>
  );
}

export function initials(value) {
  const parts = String(value || "K").trim().split(/\s+/).slice(0, 2);
  return parts.map((part) => part[0]?.toUpperCase() || "").join("") || "K";
}

export function Icon({ name }) {
  const common = { width: 16, height: 16, viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", strokeWidth: 1.8 };
  if (name === "spark") {
    return (
      <svg {...common}>
        <path d="M12 3l1.6 5.2L19 10l-5.4 1.8L12 17l-1.6-5.2L5 10l5.4-1.8L12 3z" />
      </svg>
    );
  }
  if (name === "library") {
    return (
      <svg {...common}>
        <path d="M5 5h6v14H5zM13 8h6v11h-6z" />
      </svg>
    );
  }
  if (name === "chart") {
    return (
      <svg {...common}>
        <path d="M4 19h16M7 16V9M12 16V5M17 16v-6" />
      </svg>
    );
  }
  if (name === "people") {
    return (
      <svg {...common}>
        <circle cx="9" cy="8" r="3" />
        <path d="M3.5 19c.8-2.5 2.8-4 5.5-4s4.7 1.5 5.5 4" />
        <circle cx="17" cy="9" r="2" />
        <path d="M16 19c.4-1.6 1.4-2.8 3-3.4" />
      </svg>
    );
  }
  return (
    <svg {...common}>
      <circle cx="12" cy="12" r="8" />
      <path d="M12 8v5l3 2" />
    </svg>
  );
}
