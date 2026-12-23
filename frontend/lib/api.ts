import axios, { isAxiosError, type InternalAxiosRequestConfig } from "axios";

import { clearToken, getToken, setToken } from "@/lib/auth-token";

/**
 * Backend origin as the browser sees it, e.g. http://localhost:8000 (no trailing slash).
 * Set NEXT_PUBLIC_API_BASE_URL in .env.local; see .env.example.
 */
export const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000"
).replace(/\/+$/, "");

/** Versioned API prefix for feature endpoints, e.g. `${API_PREFIX}/orders`. */
export const API_PREFIX = "/api/v1";

/** Fired when the session cannot be renewed, so the app can sign the user out. */
export const SESSION_EXPIRED_EVENT = "auth:session-expired";

/** The one HTTP client for the backend. Feature services import this, never axios directly. */
export const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10_000,
  headers: { Accept: "application/json" },
  withCredentials: true, // sends the refresh cookie
});

const REFRESH_PATH = `${API_PREFIX}/auth/refresh`;

export type Session<User> = { access_token: string; user: User };

let refreshing: Promise<unknown> | null = null;

/** A refresh token works once, so two browser tabs must take turns. */
function oneTabAtATime<T>(work: () => Promise<T>): Promise<T> {
  const locks = typeof navigator === "undefined" ? undefined : navigator.locks;
  return locks ? (locks.request("auth-refresh", work) as Promise<T>) : work();
}

/** Gets a new access token. Calls made at the same time share one request. */
export function refreshSession<User>(): Promise<Session<User>> {
  refreshing ??= oneTabAtATime(async () => {
    const { data } = await api.post<Session<User>>(REFRESH_PATH);
    setToken(data.access_token);
    return data;
  }).finally(() => {
    refreshing = null;
  });
  return refreshing as Promise<Session<User>>;
}

api.interceptors.request.use((request) => {
  const token = getToken();
  if (token) request.headers.set("Authorization", `Bearer ${token}`);
  return request;
});

type Retryable = InternalAxiosRequestConfig & { retried?: boolean };

api.interceptors.response.use(undefined, async (error: unknown) => {
  // A wrong password is also a 401, so only an "unauthorized" code means "token expired".
  if (
    !isAxiosError<{ error?: { code?: string } }>(error) ||
    error.response?.status !== 401 ||
    error.response.data?.error?.code !== "unauthorized"
  ) {
    throw error;
  }
  const request = error.config as Retryable | undefined;
  if (!request || request.retried || request.url === REFRESH_PATH) throw error;

  try {
    await refreshSession();
  } catch {
    clearToken();
    window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT));
    throw error;
  }
  request.retried = true;
  return api(request); // the request interceptor adds the new token
});
