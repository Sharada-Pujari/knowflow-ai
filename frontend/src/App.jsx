import { useEffect, useState } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { api, clearToken, getToken } from "./api";
import Shell from "./components/Shell";
import Analytics from "./pages/Analytics";
import Ask from "./pages/Ask";
import Documents from "./pages/Documents";
import History from "./pages/History";
import Login from "./pages/Login";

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
      <Route path="/login" element={user ? <Navigate to="/" /> : <Login onSuccess={setUser} />} />
      <Route element={user ? <Shell user={user} onLogout={logout} /> : <Navigate to="/login" />}>
        <Route path="/" element={<Ask />} />
        <Route path="/documents" element={<Documents user={user} />} />
        <Route path="/analytics" element={<Analytics />} />
        <Route path="/history" element={<History />} />
      </Route>
    </Routes>
  );
}
