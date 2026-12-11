"use client";

import { useEffect, useState } from "react";

import { SpinnerIcon } from "@/components/ui/icons";
import { API_BASE_URL } from "@/lib/api";
import { cn } from "@/lib/cn";
import { type BackendHealth, getBackendHealth } from "@/services/health";

type Status = BackendHealth | "checking";

const MESSAGES: Record<Status, { title: string; detail: string }> = {
  checking: { title: "Checking the backend…", detail: `Contacting ${API_BASE_URL}` },
  ok: { title: "Backend: OK", detail: "The API and its database are reachable." },
  database_unavailable: {
    title: "Backend is running, database is not",
    detail: "Start MariaDB (docker compose up -d mariadb) and check DATABASE_URL.",
  },
  unreachable: {
    title: "Cannot reach the backend",
    detail: `Nothing answered at ${API_BASE_URL}. Is the API running?`,
  },
};

/** Shows whether the frontend can talk to the backend and the backend to its database. */
export function BackendStatus() {
  const [status, setStatus] = useState<Status>("checking");
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    getBackendHealth(controller.signal).then((result) => {
      if (!controller.signal.aborted) setStatus(result);
    });
    return () => controller.abort();
  }, [attempt]);

  function retry() {
    setStatus("checking");
    setAttempt((count) => count + 1);
  }

  const { title, detail } = MESSAGES[status];

  return (
    <section
      role="status"
      aria-live="polite"
      className="flex items-start gap-3 rounded-2xl border border-border bg-surface p-4 shadow-sm"
    >
      {status === "checking" ? (
        <SpinnerIcon className="mt-0.5 size-4 text-muted" />
      ) : (
        <span
          aria-hidden
          className={cn(
            "mt-1.5 size-2.5 shrink-0 rounded-full",
            status === "ok" ? "bg-success" : status === "unreachable" ? "bg-danger" : "bg-warning",
          )}
        />
      )}
      <div className="min-w-0 flex-1">
        <p className="text-sm font-bold">{title}</p>
        <p className="mt-0.5 text-sm break-words text-muted">{detail}</p>
      </div>
      {status !== "checking" && status !== "ok" && (
        <button
          type="button"
          onClick={retry}
          className="shrink-0 rounded-xl border border-border px-3 py-1.5 text-sm font-bold text-muted transition hover:border-accent hover:text-accent"
        >
          Check again
        </button>
      )}
    </section>
  );
}
