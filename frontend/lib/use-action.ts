"use client";

import { useState } from "react";

import { AuthError } from "@/services/auth";

/** Runs one action at a time from a list, such as "deactivate", and keeps its error. */
export function useAction(onDone: () => void) {
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string>();

  async function run(action: () => Promise<void>) {
    if (pending) return;
    setPending(true);
    setError(undefined);
    try {
      await action();
      onDone();
    } catch (failure) {
      setError(
        failure instanceof AuthError ? failure.message : "Something went wrong. Please try again.",
      );
    } finally {
      setPending(false);
    }
  }

  return { pending, error, run };
}
