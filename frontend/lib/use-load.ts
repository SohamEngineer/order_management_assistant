"use client";

import { useEffect, useEffectEvent, useState } from "react";

import { AuthError } from "@/services/auth";

type Result<Data> = { id: string; data?: Data; error?: string };

/**
 * Loads data whenever `key` changes. The previous data stays visible until the new data
 * arrives, and an answer that arrives too late is ignored.
 */
export function useLoad<Data>(key: string, load: () => Promise<Data>) {
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<Result<Data>>();
  const id = `${attempt}:${key}`;
  const run = useEffectEvent(load);

  useEffect(() => {
    let active = true;
    async function start() {
      try {
        const data = await run();
        if (active) setResult({ id, data });
      } catch (error) {
        const message = error instanceof AuthError ? error.message : "Something went wrong.";
        if (active) setResult({ id, error: message });
      }
    }
    void start();
    return () => {
      active = false;
    };
  }, [id]);

  return {
    data: result?.data,
    error: result?.error,
    loading: result?.id !== id,
    reload: () => setAttempt((count) => count + 1),
  };
}
