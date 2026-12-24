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

  function handleDismissError() {
    setErrorMessage("");
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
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
              width="28"
              height="28"
              viewBox="0 0 28 28"
              fill="none"
              xmlns="http://www.w3.org/2000/svg"
            >
              <rect
                x="3"
                y="4.5"
                width="22"
                height="15.5"
                rx="2.5"
                stroke="#1E293B"
                strokeWidth="1.8"
              />
              <path
                d="M10 23.5H18M14 20V23.5"
                stroke="#1E293B"
                strokeWidth="1.8"
                strokeLinecap="round"
              />
              <path
                d="M8.5 13.5L12 10L15 12.5L19.5 8.5"
                stroke="#1976D2"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
          </div>

          <span className="login-eyebrow">HOMEPOT UK · MobiVisor</span>

          <h1 id="login-title" className="login-title">
            Restaurant Device Dashboard
          </h1>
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
            <div className="input-shell">
              <span className="input-leading-icon" aria-hidden="true">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none">
                  <circle
                    cx="12"
                    cy="12"
                    r="9"
                    stroke="currentColor"
                    strokeWidth="1.8"
                  />
                  <path
                    d="M3.6 9H20.4M3.6 15H20.4M12 3C14.5 5.6 15.8 8.7 15.8 12C15.8 15.3 14.5 18.4 12 21M12 3C9.5 5.6 8.2 8.7 8.2 12C8.2 15.3 9.5 18.4 12 21"
                    stroke="currentColor"
                    strokeWidth="1.6"
                  />
                </svg>
              </span>
              <input
                id="login-url"
                name="login_url"
                type="text"
                inputMode="url"
                autoComplete="url"
                className="field-input field-input-with-icon"
                placeholder={DEFAULT_PLACEHOLDER_URL}
                value={loginUrl}
                onChange={(event) => setLoginUrl(event.target.value)}
                aria-describedby="login-url-help"
                required
              />
            </div>
            <p id="login-url-help" className="field-help">
              Your MobiVisor site address. Data is read from here.
            </p>
          </div>

          <div className="field-group">
            <label htmlFor="login-username" className="field-label">
              Username
            </label>
            <div className="input-shell">
              <span className="input-leading-icon" aria-hidden="true">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none">
                  <circle
                    cx="12"
                    cy="8.5"
                    r="3.8"
                    stroke="currentColor"
                    strokeWidth="1.8"
                  />
                  <path
                    d="M5 19.5C5.9 16.4 8.6 14.5 12 14.5C15.4 14.5 18.1 16.4 19 19.5"
                    stroke="currentColor"
                    strokeWidth="1.8"
                    strokeLinecap="round"
                  />
                </svg>
              </span>
              <input
                id="login-username"
                name="username"
                type="text"
                autoComplete="username"
                className="field-input field-input-with-icon"
                placeholder="admin"
                value={username}
                onChange={(event) => setUsername(event.target.value)}
                required
              />
            </div>
          </div>

          <div className="field-group">
            <label htmlFor="login-password" className="field-label">
              Password
            </label>
            <div className="input-shell">
              <span className="input-leading-icon" aria-hidden="true">
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none">
                  <rect
                    x="5"
                    y="10.5"
                    width="14"
                    height="9.5"
                    rx="2.2"
                    stroke="currentColor"
                    strokeWidth="1.8"
                  />
                  <path
                    d="M8.5 10.5V7.8C8.5 5.8 10 4.2 12 4.2C14 4.2 15.5 5.8 15.5 7.8V10.5"
                    stroke="currentColor"
                    strokeWidth="1.8"
                    strokeLinecap="round"
                  />
                </svg>
              </span>
              <input
                id="login-password"
                name="password"
                type={showPassword ? "text" : "password"}
                autoComplete="current-password"
                className="field-input field-input-with-icon password-input"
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
                title={showPassword ? "Hide password" : "Show password"}
              >
                {showPassword ? (
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none">
                    <path
                      d="M3 3L21 21M10.6 10.6C10.2 11 10 11.5 10 12C10 13.1 10.9 14 12 14C12.5 14 13 13.8 13.4 13.4M9.9 5.3C10.6 5.1 11.3 5 12 5C16.5 5 20 8 22 12C21.2 13.6 20.1 15 18.8 16.1M14.1 18.7C13.4 18.9 12.7 19 12 19C7.5 19 4 16 2 12C3.1 9.8 4.7 8 6.7 6.8"
                      stroke="currentColor"
                      strokeWidth="1.8"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                    />
                  </svg>
                ) : (
                  <svg width="16" height="16" viewBox="0 0 24 24" fill="none">
                    <path
                      d="M2 12C4.5 7.5 8 5.5 12 5.5C16 5.5 19.5 7.5 22 12C19.5 16.5 16 18.5 12 18.5C8 18.5 4.5 16.5 2 12Z"
                      stroke="currentColor"
                      strokeWidth="1.8"
                    />
                    <circle
                      cx="12"
                      cy="12"
                      r="3"
                      stroke="currentColor"
                      strokeWidth="1.8"
                    />
                  </svg>
                )}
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
            {submitting ? (
              <>
                <span className="btn-spinner" aria-hidden="true" />
                Signing in…
              </>
            ) : (
              <>
                Sign in
                <span className="btn-arrow" aria-hidden="true">
                  →
                </span>
              </>
            )}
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
              !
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
      </section>
    </main>
  );
}
