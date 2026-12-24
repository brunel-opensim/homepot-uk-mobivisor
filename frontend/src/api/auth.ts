export const URL_ERROR_MESSAGE =
  "Can't reach this URL. Check the address and try again.";
export const BACKEND_UNREACHABLE_MESSAGE =
  "Cannot reach the local Python backend (127.0.0.1:8000). Start the backend server and try again.";

export class BackendUnavailableError extends Error {
  constructor(message = BACKEND_UNREACHABLE_MESSAGE) {
    super(message);
    this.name = "BackendUnavailableError";
  }
}

export interface SessionState {
  authenticated: boolean;
  csrf_token: string;
}

export interface LoginPayload {
  login_url: string;
  username: string;
  password: string;
  csrf_token: string;
}

export interface LoginResult {
  ok: boolean;
  status: number;
  username?: string;
  redirect?: string;
  login_url?: string;
  error?: string;
  csrf_token?: string;
}

/**
 * Validate and normalise a MobiVisor site URL.
 * Bare hostnames such as "homepot-win.mobivisor.com" default to HTTPS.
 */
export function normalizeLoginUrl(rawUrl: string): string | null {
  const candidate = rawUrl.trim();
  if (!candidate || /\s/.test(candidate)) {
    return null;
  }
  const withScheme = candidate.includes("://")
    ? candidate
    : `https://${candidate}`;

  let parsed: URL;
  try {
    parsed = new URL(withScheme);
  } catch {
    return null;
  }

  if (parsed.protocol !== "http:" && parsed.protocol !== "https:") {
    return null;
  }
  if (parsed.username || parsed.password || parsed.search || parsed.hash) {
    return null;
  }
  if (parsed.pathname !== "" && parsed.pathname !== "/") {
    return null;
  }
  if (
    !parsed.hostname ||
    (!parsed.hostname.includes(".") && parsed.hostname !== "localhost")
  ) {
    return null;
  }
  return `${parsed.protocol}//${parsed.host}`;
}

function extractCsrfFromHtml(html: string): string {
  const doc = new DOMParser().parseFromString(html, "text/html");
  return (
    doc.querySelector('input[name="csrf_token"]')?.getAttribute("value") || ""
  );
}

function extractLoginErrorFromHtml(html: string): string {
  const doc = new DOMParser().parseFromString(html, "text/html");
  const paragraphs = doc.querySelectorAll("main p");
  const msg = paragraphs.length > 1 ? paragraphs[1].textContent?.trim() : "";
  if (!msg) {
    return "Sign in failed. Check your credentials and try again.";
  }
  if (msg === "Invalid email or password") {
    return "Invalid username or password";
  }
  return msg;
}

async function fetchLoginCsrfToken(): Promise<{
  alreadyAuthenticated: boolean;
  csrfToken: string;
}> {
  let response: Response;
  try {
    response = await fetch("/login", {
      method: "GET",
      credentials: "same-origin",
      headers: {
        "x-homepot-fetch": "1",
        Accept: "text/html",
      },
    });
  } catch {
    throw new BackendUnavailableError();
  }

  if (response.status >= 500) {
    throw new BackendUnavailableError();
  }

  const finalPath = new URL(response.url, window.location.origin).pathname;
  if (response.redirected && finalPath === "/dashboard") {
    return { alreadyAuthenticated: true, csrfToken: "" };
  }

  const html = await response.text();
  const csrfToken = extractCsrfFromHtml(html);
  if (!csrfToken) {
    throw new BackendUnavailableError();
  }
  return { alreadyAuthenticated: false, csrfToken };
}

export async function fetchAuthSession(): Promise<SessionState> {
  let response: Response;
  try {
    response = await fetch("/api/devices", {
      method: "GET",
      credentials: "same-origin",
      headers: { Accept: "application/json" },
    });
  } catch {
    throw new BackendUnavailableError();
  }

  const contentType = response.headers.get("content-type") || "";
  if (!contentType.includes("application/json")) {
    throw new BackendUnavailableError();
  }

  if (response.status === 401) {
    const loginMeta = await fetchLoginCsrfToken();
    return {
      authenticated: loginMeta.alreadyAuthenticated,
      csrf_token: loginMeta.csrfToken,
    };
  }

  return {
    authenticated: true,
    csrf_token: "",
  };
}

export async function submitLogin(payload: LoginPayload): Promise<LoginResult> {
  let token = payload.csrf_token;
  if (!token) {
    const meta = await fetchLoginCsrfToken();
    if (meta.alreadyAuthenticated) {
      return {
        ok: true,
        status: 200,
        username: payload.username,
        redirect: "/dashboard",
        login_url: payload.login_url,
      };
    }
    token = meta.csrfToken;
  }

  const formBody = new URLSearchParams({
    email: payload.username,
    password: payload.password,
    csrf_token: token,
  });

  let response: Response;
  try {
    response = await fetch("/login", {
      method: "POST",
      credentials: "same-origin",
      headers: {
        "Content-Type": "application/x-www-form-urlencoded",
        "x-homepot-fetch": "1",
      },
      body: formBody.toString(),
    });
  } catch {
    throw new BackendUnavailableError();
  }

  if (!response.ok) {
    const html = await response.text();
    if (!html.includes("HOMEPOT UK") && response.status >= 500) {
      throw new BackendUnavailableError();
    }
    return {
      ok: false,
      status: response.status,
      error: extractLoginErrorFromHtml(html),
      csrf_token: extractCsrfFromHtml(html),
    };
  }

  const finalPath = new URL(response.url, window.location.origin).pathname;
  if (response.redirected && finalPath === "/dashboard") {
    return {
      ok: true,
      status: 200,
      username: payload.username,
      redirect: "/dashboard",
      login_url: payload.login_url,
    };
  }

  const check = await fetch("/api/devices", {
    method: "GET",
    credentials: "same-origin",
    headers: { Accept: "application/json" },
  });
  if (check.status !== 401) {
    return {
      ok: true,
      status: 200,
      username: payload.username,
      redirect: "/dashboard",
      login_url: payload.login_url,
    };
  }

  const html = await response.text();
  return {
    ok: false,
    status: response.status,
    error: extractLoginErrorFromHtml(html),
    csrf_token: extractCsrfFromHtml(html),
  };
}

export async function logoutSession(): Promise<void> {
  const discoverResponse = await fetch("/discover", {
    method: "GET",
    credentials: "same-origin",
    headers: {
      "x-homepot-fetch": "1",
      Accept: "text/html",
    },
  });
  const html = await discoverResponse.text();
  const csrfToken = extractCsrfFromHtml(html);

  const formBody = new URLSearchParams({ csrf_token: csrfToken });
  await fetch("/logout", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/x-www-form-urlencoded",
      "x-homepot-fetch": "1",
    },
    body: formBody.toString(),
  });
}
