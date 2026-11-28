import { useEffect, useState, type FormEvent } from "react";
import { createRoot } from "react-dom/client";
import {
  fetchDevAccounts,
  fetchHealth,
  fetchMe,
  type AuthMe,
  type DevAccountOption,
  type HealthInfo,
} from "./api";
import {
  firebaseConfigured,
  loginWithEmail,
  logoutFirebase,
  subscribeAuth,
} from "./firebase";
import { Buyer, OutcomesView, Worker } from "./MarketViews";
import SampleOrder from "./SampleOrder";
import "./style.css";

const DEV_TOKEN_KEY = "makewise.dev.token";

function AuthBar({
  health,
  user,
  devAccounts,
  authError,
  onSelectDevToken,
  onFirebaseLogin,
  onLogout,
}: {
  health: HealthInfo | null;
  user: AuthMe | null;
  devAccounts: DevAccountOption[];
  authError: string;
  onSelectDevToken: (token: string) => void;
  onFirebaseLogin: (email: string, password: string) => Promise<void>;
  onLogout: () => void;
}) {
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setBusy(true);
    try {
      await onFirebaseLogin(email, password);
      setPassword("");
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="auth-bar">
      <div className="auth-status">
        <span className="label">
          {health
            ? `${health.storage_mode === "postgres" ? "Neon PostgreSQL" : "Local memory store"} · ${health.auth_mode === "firebase" ? "Firebase Auth" : "Local dev accounts"}`
            : "Connecting to API…"}
        </span>
        {user ? (
          <span>
            Signed in as <b>{user.email ?? user.uid}</b> ({user.role}
            {user.maker_id ? ` · ${user.maker_id}` : ""})
          </span>
        ) : (
          <span>Not signed in (public catalogue mode)</span>
        )}
      </div>

      {user ? (
        <button type="button" onClick={onLogout}>
          Sign out
        </button>
      ) : firebaseConfigured ? (
        <form className="auth-inline" onSubmit={handleSubmit}>
          <input
            type="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="Email"
            aria-label="Email"
          />
          <input
            type="password"
            required
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            placeholder="Password"
            aria-label="Password"
          />
          <button className="primary" disabled={busy}>
            {busy ? "Signing in…" : "Sign in"}
          </button>
        </form>
      ) : (
        devAccounts.length > 0 && (
          <label className="auth-select">
            <span>Demo session</span>
            <select
              defaultValue=""
              onChange={(e) => {
                if (e.target.value) onSelectDevToken(e.target.value);
              }}
            >
              <option value="" disabled>
                Choose buyer or maker account…
              </option>
              {devAccounts.map((acc) => (
                <option key={acc.uid} value={acc.token}>
                  {acc.label}
                </option>
              ))}
            </select>
          </label>
        )
      )}
      {authError && (
        <p role="alert" className="error-text">
          {authError}
        </p>
      )}
    </div>
  );
}

function App() {
  const [route, navigate] = useState(location.hash.slice(1) || "browse");
  const [health, setHealth] = useState<HealthInfo | null>(null);
  const [devAccounts, setDevAccounts] = useState<DevAccountOption[]>([]);
  const [token, setToken] = useState<string | null>(() =>
    firebaseConfigured ? null : localStorage.getItem(DEV_TOKEN_KEY),
  );
  const [user, setUser] = useState<AuthMe | null>(null);
  const [authError, setAuthError] = useState("");

  useEffect(() => {
    const change = () => {
      navigate(location.hash.slice(1) || "browse");
      window.scrollTo(0, 0);
    };
    window.addEventListener("hashchange", change);
    return () => window.removeEventListener("hashchange", change);
  }, []);

  useEffect(() => {
    fetchHealth()
      .then((h) => {
        setHealth(h);
        if (h.auth_mode === "local_dev") {
          fetchDevAccounts().then(setDevAccounts).catch(() => {});
        }
      })
      .catch(() => setHealth(null));
  }, []);

  useEffect(() => {
    if (!firebaseConfigured) return;
    return subscribeAuth(async (fbUser) => {
      if (!fbUser) {
        setToken(null);
        setUser(null);
        return;
      }
      const idToken = await fbUser.getIdToken();
      setToken(idToken);
    });
  }, []);

  useEffect(() => {
    if (!token) {
      setUser(null);
      return;
    }
    setAuthError("");
    fetchMe(token)
      .then(setUser)
      .catch((err) => {
        setUser(null);
        setAuthError(
          err instanceof Error ? err.message : "Authentication failed.",
        );
        if (!firebaseConfigured) {
          localStorage.removeItem(DEV_TOKEN_KEY);
          setToken(null);
        }
      });
  }, [token]);

  const handleSelectDevToken = (nextToken: string) => {
    localStorage.setItem(DEV_TOKEN_KEY, nextToken);
    setToken(nextToken);
  };

  const handleFirebaseLogin = async (email: string, password: string) => {
    setAuthError("");
    try {
      const fbUser = await loginWithEmail(email, password);
      const idToken = await fbUser.getIdToken();
      setToken(idToken);
    } catch (err) {
      setAuthError(
        err instanceof Error ? err.message : "Could not sign in.",
      );
    }
  };

  const handleLogout = async () => {
    setAuthError("");
    if (firebaseConfigured) {
      await logoutFirebase();
    } else {
      localStorage.removeItem(DEV_TOKEN_KEY);
    }
    setToken(null);
    setUser(null);
  };

  return (
    <>
      <header>
        <a href="#browse">MakeWise</a>
        <nav aria-label="Workspace">
          <a href="#browse">Browse makers</a>
          <a href="#sent">My enquiries</a>
          <a href="#worker/profile">Workshop workspace</a>
          <a href="#outcomes">Outcomes &amp; exposure</a>
        </nav>
      </header>
      <main>
        <AuthBar
          health={health}
          user={user}
          devAccounts={devAccounts}
          authError={authError}
          onSelectDevToken={handleSelectDevToken}
          onFirebaseLogin={handleFirebaseLogin}
          onLogout={handleLogout}
        />
        {route === "sample" ? (
          <SampleOrder />
        ) : route === "outcomes" ? (
          <OutcomesView />
        ) : route.startsWith("worker/") ? (
          <Worker tab={route.split("/")[1]} user={user} token={token} />
        ) : (
          <Buyer route={route} user={user} token={token} />
        )}
        <footer className="actions-row">
          <a href="#sample">Example production assessment</a>
          <span>·</span>
          <a href="#outcomes">Outcomes & exposure</a>
        </footer>
      </main>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
