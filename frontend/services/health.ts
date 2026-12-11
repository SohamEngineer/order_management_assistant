import { isAxiosError } from "axios";

import { api } from "@/lib/api";

/**
 * - `ok`: the backend answered and its database is reachable.
 * - `database_unavailable`: the backend answered, but cannot reach the database.
 * - `unreachable`: no answer from the backend (not running, wrong URL, or blocked by CORS).
 */
export type BackendHealth = "ok" | "database_unavailable" | "unreachable";

/** Calls the backend readiness check. Never throws. */
export async function getBackendHealth(signal?: AbortSignal): Promise<BackendHealth> {
  try {
    const { data } = await api.get<{ status: string }>("/health/ready", { signal });
    return data.status === "ok" ? "ok" : "database_unavailable";
  } catch (error) {
    if (isAxiosError(error) && error.response?.status === 503) {
      return "database_unavailable";
    }
    return "unreachable";
  }
}
