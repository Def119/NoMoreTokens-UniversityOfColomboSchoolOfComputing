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
import {
  IconLogOut,
  IconUser,
  MakeWiseLogo,
} from "./Icons";
import { Buyer, OutcomesView, Worker } from "./MarketViews";
import SampleOrder from "./SampleOrder";
import { Modal } from "./UiPrimitives";
import "./style.css";

const DEV_TOKEN_KEY = "makewise.dev.token";

function HeaderAuthControls({
  user,
  devAccounts,
  onSelectDevToken,
  onOpenSignIn,
  onLogout,
}: {
  user: AuthMe | null;
  devAccounts: DevAccountOption[];
  onSelectDevToken: (token: string) => void;
  onOpenSignIn: () => void;
  onLogout: () => void;
}) {
  if (user) {
    return (
      <div className="header-auth">
        <span className="user-pill">
          <IconUser size={14} />
          <span>{user.email ?? user.uid}</span>
          <span className="role-chip">
            {user.role}
            {user.maker_id ? ` · ${user.maker_id}` : ""}
          </span>
        </span>
        <button type="button" className="header-btn" onClick={onLogout}>
          <IconLogOut size={14} />
          Sign out
        </button>
      </div>
    );
  }

  if (firebaseConfigured) {
    return (
      <div className="header-auth">
        <button
          type="button"
          className="header-btn header-btn-accent"
          onClick={onOpenSignIn}
        >
          <IconUser size={14} />
          Sign in
        </button>
      </div>
    );
  }

  if (devAccounts.length > 0) {
    return (
      <div className="header-auth">
        <select
          className="header-select"
          aria-label="Demo session"
          defaultValue=""
          onChange={(e) => {
            if (e.target.value) onSelectDevToken(e.target.value);
          }}
        >
          <option value="" disabled>
            Demo session: Sign in…
          </option>
          {devAccounts.map((acc) => (
            <option key={acc.uid} value={acc.token}>
              {acc.label}
            </option>
          ))}
        </select>
      </div>
    );
  }

  return (
    <div className="header-auth">
      <span className="user-pill">Public catalogue</span>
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
  const [signInOpen, setSignInOpen] = useState(false);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [signInBusy, setSignInBusy] = useState(false);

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

  const handleFirebaseSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setAuthError("");
    setSignInBusy(true);
    try {
      const fbUser = await loginWithEmail(email, password);
      const idToken = await fbUser.getIdToken();
      setToken(idToken);
      setPassword("");
      setSignInOpen(false);
    } catch (err) {
      setAuthError(
        err instanceof Error ? err.message : "Could not sign in.",
      );
    } finally {
      setSignInBusy(false);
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

  const isBrowseActive = route === "browse" || route.startsWith("maker/");
  const isSentActive = route === "sent";
  const isWorkerActive = route.startsWith("worker/");
  const isOutcomesActive = route === "outcomes";

  return (
    <>
      <div className="announcement-bar">
        Colombo Artisan Collective · Verified Workshops · Direct Custom Fabrication &amp; Live Scheduling
      </div>

      <header className="site-header">
        <div className="header-inner">
          <a href="#browse" className="brand-link">
            <MakeWiseLogo size={26} />
            <span className="brand-wordmark">MAKEWISE</span>
          </a>

          <nav className="header-nav" aria-label="Workspace">
            <a
              href="#browse"
              className="nav-link"
              aria-current={isBrowseActive ? "page" : undefined}
            >
              Explore Studios
            </a>
            <a
              href="#sent"
              className="nav-link"
              aria-current={isSentActive ? "page" : undefined}
            >
              My Enquiries
            </a>
            <a
              href="#worker/profile"
              className="nav-link"
              aria-current={isWorkerActive ? "page" : undefined}
            >
              Workshop Portal
            </a>
            <a
              href="#outcomes"
              className="nav-link"
              aria-current={isOutcomesActive ? "page" : undefined}
            >
              Outcomes
            </a>
          </nav>

          <HeaderAuthControls
            user={user}
            devAccounts={devAccounts}
            onSelectDevToken={handleSelectDevToken}
            onOpenSignIn={() => setSignInOpen(true)}
            onLogout={handleLogout}
          />
        </div>
      </header>

      <main className={route === "browse" ? "main-storefront" : undefined}>
        {authError && (
          <p role="alert" className="error-text">
            {authError}
          </p>
        )}

        {route === "sample" ? (
          <SampleOrder />
        ) : route === "outcomes" ? (
          <OutcomesView />
        ) : route.startsWith("worker/") ? (
          <Worker tab={route.split("/")[1]} user={user} token={token} />
        ) : (
          <Buyer route={route} user={user} token={token} />
        )}

        <footer className="site-footer">
          <div className="footer-brand-note">
            <span className="status-dot" aria-hidden="true" />
            <span>
              {health
                ? `${health.storage_mode === "postgres" ? "Neon PostgreSQL" : "Local memory store"} · ${
                    health.auth_mode === "firebase" ? "Firebase Auth" : "Local dev session"
                  } · ${health.model_provider} provider`
                : "Connecting to MakeWise API…"}
            </span>
          </div>
          <div className="actions-row footer-links">
            <a href="#browse">Workshop catalogue</a>
            <span>·</span>
            <a href="#sample">Example production assessment</a>
            <span>·</span>
            <a href="#outcomes">Outcomes &amp; exposure</a>
          </div>
        </footer>
      </main>

      <Modal
        open={signInOpen}
        title="Sign in to MakeWise"
        subtitle="Use your buyer or workshop studio credentials"
        size="sm"
        onClose={() => setSignInOpen(false)}
      >
        <form onSubmit={handleFirebaseSubmit}>
          <label>
            Email
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="studio@makewise.local"
            />
          </label>
          <label>
            Password
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="••••••••"
            />
          </label>
          {authError && (
            <p role="alert" className="error-text">
              {authError}
            </p>
          )}
          <div className="actions-row">
            <button className="primary" disabled={signInBusy}>
              {signInBusy ? "Signing in…" : "Sign in"}
            </button>
            <button type="button" onClick={() => setSignInOpen(false)}>
              Cancel
            </button>
          </div>
        </form>
      </Modal>
    </>
  );
}

createRoot(document.getElementById("root")!).render(<App />);
