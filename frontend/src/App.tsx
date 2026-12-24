import { useCallback, useEffect, useState } from "react";
import { fetchAuthSession, logoutSession } from "./api/auth";
import { DashboardPage } from "./pages/DashboardPage";
import { LoginPage } from "./pages/LoginPage";

const REMEMBERED_URL_KEY = "homepot.mobivisor.rememberedUrl";
const LAST_USERNAME_KEY = "homepot.mobivisor.lastUsername";

function readStorage(key: string, fallback: string = ""): string {
  try {
    return window.localStorage.getItem(key) || fallback;
  } catch {
    return fallback;
  }
}

function writeStorage(key: string, value: string): void {
  try {
    window.localStorage.setItem(key, value);
  } catch {
    // Ignore storage errors in restricted browser contexts.
  }
}

export function App() {
  const [checking, setChecking] = useState<boolean>(true);
  const [authenticated, setAuthenticated] = useState<boolean>(false);
  const [username, setUsername] = useState<string>(() =>
    readStorage(LAST_USERNAME_KEY, "admin")
  );
  const [loginUrl, setLoginUrl] = useState<string>(() =>
    readStorage(REMEMBERED_URL_KEY)
  );
  const [initialCsrfToken, setInitialCsrfToken] = useState<string>("");

  const syncPath = useCallback((nextPath: string) => {
    if (window.location.pathname !== nextPath) {
      window.history.pushState({}, "", nextPath);
    }
  }, []);

  useEffect(() => {
    let active = true;
    fetchAuthSession()
      .then((session) => {
        if (!active) return;
        setInitialCsrfToken(session.csrf_token);
        if (session.authenticated) {
          setAuthenticated(true);
          if (
            window.location.pathname === "/" ||
            window.location.pathname === "/login"
          ) {
            syncPath("/dashboard");
          }
        } else {
          setAuthenticated(false);
          if (window.location.pathname === "/dashboard") {
            syncPath("/login");
          }
        }
      })
      .catch(() => {
        if (active) {
          setAuthenticated(false);
        }
      })
      .finally(() => {
        if (active) {
          setChecking(false);
        }
      });

    return () => {
      active = false;
    };
  }, [syncPath]);

  useEffect(() => {
    function handlePopState() {
      if (authenticated && window.location.pathname !== "/dashboard") {
        syncPath("/dashboard");
      } else if (!authenticated && window.location.pathname === "/dashboard") {
        syncPath("/login");
      }
    }
    window.addEventListener("popstate", handlePopState);
    return () => window.removeEventListener("popstate", handlePopState);
  }, [authenticated, syncPath]);

  async function handleLogout() {
    try {
      await logoutSession();
    } finally {
      setAuthenticated(false);
      setInitialCsrfToken("");
      syncPath("/login");
    }
  }

  if (checking) {
    return (
      <main className="login-page">
        <p className="app-loading">Loading…</p>
      </main>
    );
  }

  if (authenticated) {
    return (
      <DashboardPage
        username={username}
        loginUrl={loginUrl}
        onLogout={handleLogout}
        onUnauthorized={() => {
          setAuthenticated(false);
          syncPath("/login");
        }}
      />
    );
  }

  return (
    <LoginPage
      initialCsrfToken={initialCsrfToken}
      onLoginSuccess={({ username: signedInUser, loginUrl: nextUrl }) => {
        setUsername(signedInUser);
        writeStorage(LAST_USERNAME_KEY, signedInUser);
        setLoginUrl(nextUrl);
        setAuthenticated(true);
        syncPath("/dashboard");
      }}
    />
  );
}

export default App;
