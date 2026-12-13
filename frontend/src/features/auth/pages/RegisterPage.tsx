import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../../../app/auth-context";
import { Button } from "../../../components/ui/Button";
import { explainApiError } from "../../../lib/api/errors";

export function RegisterPage() {
  const { signUp } = useAuth();
  const navigate = useNavigate();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [formError, setFormError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError("");
    const normalizedName = name.trim();
    const normalizedEmail = email.trim();
    if (!normalizedName) return setFormError("Enter your full name.");
    if (!/^\S+@\S+\.\S+$/.test(normalizedEmail))
      return setFormError("Enter a valid email address.");
    if (password.length < 12)
      return setFormError("Use a password with at least 12 characters.");

    setBusy(true);
    try {
      await signUp({ name: normalizedName, email: normalizedEmail, password });
      navigate("/login", {
        replace: true,
        state: { registrationSuccess: true },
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
        <h1>Create your account</h1>
        <p className="muted">
          A few details, then you can explore upcoming events.
        </p>
        {formError ? (
          <div className="form-error" role="alert">
            {formError}
          </div>
        ) : null}
        <form onSubmit={submit} noValidate>
          <div className="field">
            <label htmlFor="register-name">Full name</label>
            <input
              id="register-name"
              name="name"
              type="text"
              autoComplete="name"
              value={name}
              onChange={(event) => setName(event.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="register-email">Email</label>
            <input
              id="register-email"
              name="email"
              type="email"
              autoComplete="email"
              value={email}
              onChange={(event) => setEmail(event.target.value)}
            />
          </div>
          <div className="field">
            <label htmlFor="register-password">Password</label>
            <input
              id="register-password"
              name="password"
              type="password"
              autoComplete="new-password"
              minLength={12}
              aria-describedby="password-hint"
              value={password}
              onChange={(event) => setPassword(event.target.value)}
            />
            <p className="field-hint" id="password-hint">
              At least 12 characters.
            </p>
          </div>
          <Button className="auth-submit" type="submit" disabled={busy}>
            {busy ? (
              <>
                <span className="spinner" aria-hidden="true" /> Creating
                account…
              </>
            ) : (
              "Create account"
            )}
          </Button>
        </form>
        <p className="auth-switch">
          Already registered? <Link to="/login">Sign in</Link>
        </p>
      </div>
    </main>
  );
}
