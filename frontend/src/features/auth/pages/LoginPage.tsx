import { useState, type FormEvent } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { useAuth } from "../../../app/auth-context";
import { Button } from "../../../components/ui/Button";
import { explainApiError } from "../../../lib/api/errors";

export function LoginPage() {
  const {
    signIn,
    expired,
    error: sessionError,
    clearExpiredNotice,
  } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const registrationSuccess = (
    location.state as { registrationSuccess?: boolean } | null
  )?.registrationSuccess;
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [formError, setFormError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError("");
    clearExpiredNotice();
    const normalizedEmail = email.trim();
    if (!/^\S+@\S+\.\S+$/.test(normalizedEmail)) {
      setFormError("Enter a valid email address.");
      return;
    }
    if (!password) {
      setFormError("Enter your password.");
      return;
    }
    setBusy(true);
    try {
      await signIn({ email: normalizedEmail, password });
      const destination = (location.state as { from?: string } | null)?.from;
      navigate(destination?.startsWith("/") ? destination : "/events", {
        replace: true,
      });
    } catch (error) {
      setFormError(explainApiError(error));
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="auth-page">
      <div className="auth-card">
        <Link
          className="brand auth-brand"
          to="/login"
          aria-label="Incubyte Events"
        >
          Incubyte<span>.</span>Events
        </Link>
        <h1>Welcome back</h1>
        <p className="muted">Sign in to see what’s on.</p>
        {registrationSuccess ? (
          <div className="form-note" role="status">
            Account created. Sign in with your new credentials.
          </div>
        ) : null}
        {expired ? (
          <div className="form-note" role="status">
            Your session expired. Sign in again to continue.
          </div>
        ) : null}
        {sessionError && !expired ? (
          <div className="form-note" role="alert">
            {explainApiError(sessionError)} Your session could not be restored.
            Sign in again to continue.
          </div>
        ) : null}
        {formError ? (
          <div className="form-error" role="alert">
            {formError}
          </div>
        ) : null}
        <form onSubmit={submit} noValidate>
          <div className="field">
            <label htmlFor="login-email">Email</label>
            <input
              id="login-email"
              name="email"
              type="email"
              autoComplete="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
              aria-invalid={Boolean(
                formError && !/^\S+@\S+\.\S+$/.test(email.trim()),
              )}
            />
          </div>
          <div className="field">
            <label htmlFor="login-password">Password</label>
            <input
              id="login-password"
              name="password"
              type="password"
              autoComplete="current-password"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
          </div>
          <Button className="auth-submit" type="submit" disabled={busy}>
            {busy ? (
              <>
                <span className="spinner" aria-hidden="true" /> Signing in…
              </>
            ) : (
              "Sign in"
            )}
          </Button>
        </form>
        <p className="auth-switch">
          New here? <Link to="/register">Create an account</Link>
        </p>
      </div>
    </main>
  );
}
