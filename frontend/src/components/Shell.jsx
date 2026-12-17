import { NavLink, Outlet } from "react-router-dom";

const links = [
  ["/", "Ask"],
  ["/documents", "Documents"],
  ["/analytics", "Sales"],
  ["/history", "History"],
];

export default function Shell({ user, onLogout }) {
  return (
    <div className="min-h-screen md:grid md:grid-cols-[240px_1fr]">
      <aside className="border-b border-zinc-800 bg-zinc-950 md:min-h-screen md:border-b-0 md:border-r">
        <div className="px-5 py-5">
          <p className="text-lg font-semibold tracking-tight">KnowFlow</p>
          <p className="text-sm text-zinc-400">Company knowledge</p>
        </div>
        <nav className="flex gap-2 overflow-x-auto px-3 pb-4 md:block md:space-y-1 md:px-3">
          {links.map(([to, label]) => (
            <NavLink
              key={to}
              to={to}
              end={to === "/"}
              className={({ isActive }) =>
                `block rounded-lg px-3 py-2 text-sm ${isActive ? "bg-indigo-500 text-white" : "text-zinc-300 hover:bg-zinc-900"}`
              }
            >
              {label}
            </NavLink>
          ))}
        </nav>
        <div className="hidden px-5 py-4 text-sm text-zinc-400 md:block">
          <p className="text-zinc-200">{user.name}</p>
          <p>{user.role}</p>
          <p>{user.department}</p>
          <button className="mt-3 text-indigo-300" onClick={onLogout} type="button">
            Sign out
          </button>
        </div>
      </aside>
      <div>
        <div className="flex items-center justify-between border-b border-zinc-800 px-4 py-3 md:hidden">
          <p className="text-sm text-zinc-300">{user.name}</p>
          <button className="text-sm text-indigo-300" onClick={onLogout} type="button">
            Sign out
          </button>
        </div>
        <main className="mx-auto max-w-5xl px-4 py-6 md:px-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
