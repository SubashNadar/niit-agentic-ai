import { useState, type FormEvent } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { api, ApiError } from "../api";
import { useAuth } from "../auth";

interface Props {
  mode: "login" | "signup";
}

export default function Auth({ mode }: Props) {
  const { signIn } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const returnTo = (location.state as { from?: string; fromState?: unknown } | null) ?? null;
  const from = returnTo?.from ?? "/plans";
  const isSignup = mode === "signup";

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const token = isSignup ? await api.signup(email, password) : await api.login(email, password);
      signIn(token.access_token);
      navigate(from, { replace: true, state: returnTo?.fromState ?? null });
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not reach the server. Try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="split reveal">
      <div className="stack">
        <h1>{isSignup ? "Create your account" : "Welcome back"}</h1>
        <p className="muted">
          {isSignup
            ? "Your account starts with one free credit, enough for one complete plan."
            : "Log in to see your plans and credit balance."}
        </p>
      </div>
      <form className="stack" onSubmit={onSubmit} noValidate={false}>
        <label className="field">
          <span>Email</span>
          <input
            type="email"
            name="email"
            autoComplete="email"
            required
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />
        </label>
        <label className="field">
          <span>Password (8 characters or more)</span>
          <input
            type="password"
            name="password"
            autoComplete={isSignup ? "new-password" : "current-password"}
            required
            minLength={8}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
        </label>
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        <div className="actions">
          <button className="btn" type="submit" disabled={busy}>
            {busy ? "Working" : isSignup ? "Create account" : "Log in"}
          </button>
        </div>
        <p className="muted">
          {isSignup ? (
            <>
              Already have an account? <Link to="/login" state={location.state}>Log in</Link>
            </>
          ) : (
            <>
              New here? <Link to="/signup" state={location.state}>Create an account</Link>
            </>
          )}
        </p>
      </form>
    </section>
  );
}
