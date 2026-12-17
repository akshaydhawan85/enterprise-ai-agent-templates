import React, { useState, useEffect } from "react";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import Layout from "./components/Layout";
import SearchWizard from "./components/SearchWizard";
import PriorArtResults from "./components/PriorArtResults";
import ClaimChart from "./components/ClaimChart";
import PatentabilityReport from "./components/PatentabilityReport";
import FTOMatrix from "./components/FTOMatrix";
import LandscapeMap from "./components/LandscapeMap";
import CompetitorTracker from "./components/CompetitorTracker";
import PatentViewer from "./components/PatentViewer";
import AuditLog from "./components/AuditLog";
import type { User } from "./types";

export default function App() {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = localStorage.getItem("token");
    if (token) {
      fetch("/api/auth/me", { headers: { Authorization: `Bearer ${token}` } })
        .then((r) => (r.ok ? r.json() : Promise.reject()))
        .then(setUser)
        .catch(() => localStorage.removeItem("token"))
        .finally(() => setLoading(false));
    } else {
      setLoading(false);
    }
  }, []);

  if (loading) return <div className="flex h-screen items-center justify-center text-lg">Loading...</div>;

  if (!user) return <LoginPage onLogin={setUser} />;

  return (
    <BrowserRouter>
      <Layout user={user} onLogout={() => { localStorage.removeItem("token"); setUser(null); }}>
        <Routes>
          <Route path="/" element={<Navigate to="/searches" replace />} />
          <Route path="/searches" element={<SearchWizard />} />
          <Route path="/searches/:id" element={<PriorArtResults />} />
          <Route path="/claims/:id" element={<ClaimChart />} />
          <Route path="/analysis" element={<PatentabilityReport />} />
          <Route path="/fto" element={<FTOMatrix />} />
          <Route path="/landscapes" element={<LandscapeMap />} />
          <Route path="/competitors" element={<CompetitorTracker />} />
          <Route path="/patents/:id" element={<PatentViewer />} />
          <Route path="/audit" element={<AuditLog />} />
        </Routes>
      </Layout>
    </BrowserRouter>
  );
}

function LoginPage({ onLogin }: { onLogin: (u: User) => void }) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [name, setName] = useState("");
  const [isRegister, setIsRegister] = useState(false);
  const [error, setError] = useState("");

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      const url = isRegister ? "/api/auth/register" : "/api/auth/login";
      const body = isRegister ? { email, password, full_name: name } : { email, password };
      const res = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
      if (!res.ok) throw new Error((await res.json()).detail || "Failed");
      const data = await res.json();
      localStorage.setItem("token", data.access_token);
      onLogin(data.user);
    } catch (err: any) {
      setError(err.message);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-patent-50">
      <form onSubmit={submit} className="w-full max-w-md rounded-lg bg-white p-8 shadow-lg">
        <h1 className="mb-6 text-2xl font-bold text-patent-800">Patent Search Agent</h1>
        {error && <p className="mb-4 text-sm text-red-600">{error}</p>}
        {isRegister && (
          <input className="mb-3 w-full rounded border p-2" placeholder="Full Name" value={name} onChange={(e) => setName(e.target.value)} required />
        )}
        <input className="mb-3 w-full rounded border p-2" type="email" placeholder="Email" value={email} onChange={(e) => setEmail(e.target.value)} required />
        <input className="mb-4 w-full rounded border p-2" type="password" placeholder="Password" value={password} onChange={(e) => setPassword(e.target.value)} required />
        <button type="submit" className="w-full rounded bg-patent-600 p-2 text-white hover:bg-patent-700">
          {isRegister ? "Register" : "Login"}
        </button>
        <p className="mt-4 text-center text-sm text-gray-500">
          {isRegister ? "Have an account?" : "No account?"}{" "}
          <button type="button" className="text-patent-600 underline" onClick={() => setIsRegister(!isRegister)}>
            {isRegister ? "Login" : "Register"}
          </button>
        </p>
      </form>
    </div>
  );
}
