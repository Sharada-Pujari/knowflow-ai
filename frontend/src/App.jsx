import { useEffect, useState } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { api, clearToken, getToken } from "./api";
import Shell from "./components/Shell";
import AdminHome from "./pages/AdminHome";
import Analytics from "./pages/Analytics";
import Ask from "./pages/Ask";
import Documents from "./pages/Documents";
import History from "./pages/History";
import Login from "./pages/Login";
import People from "./pages/People";

function homeFor(user) {
  return user.role === "admin" ? "/admin" : "/";
}

export default function App() {
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(false);

  useEffect(() => {
    if (!getToken()) {
      setReady(true);
      return;
    }
    api("/api/auth/me")
      .then(setUser)
      .catch(() => {
        clearToken();
        setUser(null);
      })
      .finally(() => setReady(true));
  }, []);

  function logout() {
    clearToken();
    setUser(null);
  }

  if (!ready) {
    return <p className="p-8 text-zinc-400">Loading…</p>;
  }

  return (
    <Routes>
      <Route path="/login" element={user ? <Navigate to={homeFor(user)} /> : <Login onSuccess={setUser} />} />
      <Route element={user ? <Shell user={user} onLogout={logout} /> : <Navigate to="/login" />}>
        <Route path="/" element={<Ask />} />
        <Route path="/history" element={<History />} />
        <Route path="/admin" element={user?.role === "admin" ? <AdminHome /> : <Navigate to="/" />} />
        <Route path="/documents" element={user?.role === "admin" ? <Documents user={user} /> : <Navigate to="/" />} />
        <Route path="/people" element={user?.role === "admin" ? <People /> : <Navigate to="/" />} />
        <Route path="/analytics" element={user?.role === "admin" ? <Analytics /> : <Navigate to="/" />} />
      </Route>
    </Routes>
  );
}
