import { FormEvent, useEffect, useState } from "react";
import {
  BACKEND_UNREACHABLE_MESSAGE,
  BackendUnavailableError,
  URL_ERROR_MESSAGE,
  fetchAuthSession,
  normalizeLoginUrl,
  submitLogin,
} from "../api/auth";

const STORAGE_URL_KEY = "homepot.mobivisor.rememberedUrl";
const STORAGE_REMEMBER_KEY = "homepot.mobivisor.rememberUrlEnabled";
const DEFAULT_PLACEHOLDER_URL = "https://homepot-win.mobivisor.com";

function readInitialRememberState(): { url: string; remember: boolean } {
  try {
    const rememberRaw = window.localStorage.getItem(STORAGE_REMEMBER_KEY);
    const remember = rememberRaw === null ? true : rememberRaw === "true";
    const savedUrl = window.localStorage.getItem(STORAGE_URL_KEY) || "";
    return { url: remember ? savedUrl : "", remember };
  } catch {
    return { url: "", remember: true };
  }
}

function persistRememberedUrl(url: string, remember: boolean): void {
  try {
    window.localStorage.setItem(STORAGE_REMEMBER_KEY, String(remember));
    if (remember && url) {
      window.localStorage.setItem(STORAGE_URL_KEY, url);
    } else {
      window.localStorage.removeItem(STORAGE_URL_KEY);
    }
  } catch {
    // Ignore storage errors in restricted browser contexts.
  }
}

interface LoginPageProps {
  initialCsrfToken?: string;
  onLoginSuccess?: (info: {
    username: string;
    loginUrl: string;
    csrfToken: string;
  }) => void;
}

export function LoginPage({
  initialCsrfToken = "",
  onLoginSuccess,
}: LoginPageProps) {
  const initial = readInitialRememberState();
  const [loginUrl, setLoginUrl] = useState<string>(initial.url);
  const [username, setUsername] = useState<string>("");
  const [password, setPassword] = useState<string>("");
  const [showPassword, setShowPassword] = useState<boolean>(false);
  const [rememberUrl, setRememberUrl] = useState<boolean>(initial.remember);
  const [csrfToken, setCsrfToken] = useState<string>(initialCsrfToken);
  const [errorMessage, setErrorMessage] = useState<string>("");
  const [isPreviewError, setIsPreviewError] = useState<boolean>(false);
  const [submitting, setSubmitting] = useState<boolean>(false);
  const [signedInUrl, setSignedInUrl] = useState<string | null>(null);

  useEffect(() => {
    if (initialCsrfToken) {
      setCsrfToken(initialCsrfToken);
      return;
    }
    let active = true;
    fetchAuthSession()
      .then((session) => {
        if (!active) return;
        setCsrfToken(session.csrf_token);
        if (session.authenticated) {
          setSignedInUrl(initial.url || DEFAULT_PLACEHOLDER_URL);
        }
      })
      .catch(() => {
        // Keep form interactive; submit handler will retry session fetch if needed.
      });
    return () => {
      active = false;
    };
  }, [initial.url, initialCsrfToken]);

  function handleRememberChange(checked: boolean) {
    setRememberUrl(checked);
    const normalized = normalizeLoginUrl(loginUrl);
    persistRememberedUrl(normalized || loginUrl.trim(), checked);
  }

  function handleTogglePreviewError() {
    if (isPreviewError) {
      setIsPreviewError(false);
      setErrorMessage("");
      return;
    }
    setIsPreviewError(true);
    setErrorMessage(URL_ERROR_MESSAGE);
  }

  function handleDismissError() {
    setIsPreviewError(false);
    setErrorMessage("");
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setIsPreviewError(false);
    setErrorMessage("");

    const normalizedUrl = normalizeLoginUrl(loginUrl);
    if (!normalizedUrl) {
      setErrorMessage(URL_ERROR_MESSAGE);
      return;
    }

    const trimmedUser = username.trim();
    if (!trimmedUser || !password) {
      setErrorMessage("Enter your username and password to sign in.");
      return;
    }

    setLoginUrl(normalizedUrl);
    persistRememberedUrl(normalizedUrl, rememberUrl);
    setSubmitting(true);

    try {
      let token = csrfToken;
      if (!token) {
        const session = await fetchAuthSession();
        token = session.csrf_token;
        setCsrfToken(token);
      }

      const result = await submitLogin({
        login_url: normalizedUrl,
        username: trimmedUser,
        password,
        csrf_token: token,
      });

      if (result.csrf_token) {
        setCsrfToken(result.csrf_token);
      }

      if (!result.ok) {
        setErrorMessage(
          result.error || "Sign in failed. Check your credentials and try again."
        );
        return;
      }

      const targetRedirect = result.redirect || "/dashboard";
      setSignedInUrl(result.login_url || normalizedUrl);
      if (onLoginSuccess) {
        onLoginSuccess({
          username: result.username || trimmedUser,
          loginUrl: result.login_url || normalizedUrl,
          csrfToken: result.csrf_token || token,
        });
        return;
      }
      window.location.assign(targetRedirect);
    } catch (error) {
      if (error instanceof BackendUnavailableError) {
        setErrorMessage(error.message);
      } else {
        setErrorMessage(BACKEND_UNREACHABLE_MESSAGE);
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="login-page">
      <section className="login-card" aria-labelledby="login-title">
        <div className="login-header">
          <div className="login-icon" aria-hidden="true">
            <svg
              width="48"
              height="48"
              viewBox="0 0 48 48"
              fill="none"
              xmlns="http://www.w3.org/2000/svg"
            >
              <rect
                x="6"
                y="9"
                width="36"
                height="25"
                rx="3"
                stroke="#9E9E9E"
                strokeWidth="2"
              />
              <path
                d="M17 40H31M24 34V40"
                stroke="#9E9E9E"
                strokeWidth="2"
                strokeLinecap="round"
              />
              <path
                d="M15 23L20.5 18L25 22L33 15"
                stroke="#1976D2"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
          </div>

          <h1 id="login-title" className="login-title">
            Restaurant Device Dashboard
          </h1>

          <span className="readonly-badge">
            <svg
              width="13"
              height="13"
              viewBox="0 0 24 24"
              fill="none"
              aria-hidden="true"
            >
              <path
                d="M2 12C4.5 7.5 8 5.5 12 5.5C16 5.5 19.5 7.5 22 12C19.5 16.5 16 18.5 12 18.5C8 18.5 4.5 16.5 2 12Z"
                stroke="currentColor"
                strokeWidth="2"
              />
              <circle
                cx="12"
                cy="12"
                r="3"
                stroke="currentColor"
                strokeWidth="2"
              />
            </svg>
            Read-only
          </span>
        </div>

        {signedInUrl && !errorMessage ? (
          <div className="session-banner" role="status">
            <span>Signed in for {signedInUrl}.</span>
            <a href="/dashboard">Open Dashboard</a>
          </div>
        ) : null}

        <form className="login-form" onSubmit={handleSubmit} noValidate>
          <div className="field-group">
            <label htmlFor="login-url" className="field-label">
              Login URL (MobiVisor URL)
            </label>
            <input
              id="login-url"
              name="login_url"
              type="text"
              inputMode="url"
              autoComplete="url"
              className="field-input"
              placeholder={DEFAULT_PLACEHOLDER_URL}
              value={loginUrl}
              onChange={(event) => setLoginUrl(event.target.value)}
              aria-describedby="login-url-help"
              required
            />
            <p id="login-url-help" className="field-help">
              Your MobiVisor site address. Data is read from here.
            </p>
          </div>

          <div className="field-group">
            <label htmlFor="login-username" className="field-label">
              Username
            </label>
            <input
              id="login-username"
              name="username"
              type="text"
              autoComplete="username"
              className="field-input"
              placeholder="admin"
              value={username}
              onChange={(event) => setUsername(event.target.value)}
              required
            />
          </div>

          <div className="field-group">
            <label htmlFor="login-password" className="field-label">
              Password
            </label>
            <div className="password-wrapper">
              <input
                id="login-password"
                name="password"
                type={showPassword ? "text" : "password"}
                autoComplete="current-password"
                className="field-input password-input"
                placeholder="••••••••"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                required
              />
              <button
                type="button"
                className="password-toggle"
                onClick={() => setShowPassword((prev) => !prev)}
                aria-label={showPassword ? "Hide password" : "Show password"}
              >
                {showPassword ? "Hide" : "Show"}
              </button>
            </div>
          </div>

          <label className="remember-row">
            <input
              type="checkbox"
              className="remember-checkbox"
              checked={rememberUrl}
              onChange={(event) => handleRememberChange(event.target.checked)}
            />
            <span>Remember this URL</span>
          </label>

          <button
            type="submit"
            className="signin-button"
            disabled={submitting}
          >
            {submitting ? "Signing in…" : "Sign in"}
          </button>
        </form>

        {errorMessage ? (
          <div
            className="error-banner"
            role="alert"
            title="Click to dismiss"
            onClick={handleDismissError}
          >
            <span className="error-mark" aria-hidden="true">
              ✗
            </span>
            <span className="error-text">{errorMessage}</span>
            <button
              type="button"
              className="error-dismiss"
              aria-label="Dismiss error"
              onClick={(event) => {
                event.stopPropagation();
                handleDismissError();
              }}
            >
              ×
            </button>
          </div>
        ) : null}

        <div className="login-footer">
          <button
            type="button"
            className="preview-error-link"
            onClick={handleTogglePreviewError}
          >
            {isPreviewError ? "Hide error state" : "Preview error state"}
          </button>
          <p className="footer-caption">
            Uses the existing MobiVisor sign-in. This dashboard never changes
            devices.
          </p>
        </div>
      </section>
    </main>
  );
}
