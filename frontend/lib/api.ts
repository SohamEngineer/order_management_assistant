import axios from "axios";

/**
 * Backend origin as the browser sees it, e.g. http://localhost:8000 (no trailing slash).
 * Set NEXT_PUBLIC_API_BASE_URL in .env.local; see .env.example.
 */
export const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000"
).replace(/\/+$/, "");

/** Versioned API prefix for feature endpoints, e.g. `${API_PREFIX}/orders`. */
export const API_PREFIX = "/api/v1";

/** The one HTTP client for the backend. Feature services import this, never axios directly. */
export const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 10_000,
  headers: { Accept: "application/json" },
});
