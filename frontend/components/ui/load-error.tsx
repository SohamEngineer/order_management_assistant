import { smallButton } from "./button-styles";

/** Shown in place of data that could not be loaded. */
export function LoadError({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div
      role="alert"
      className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-danger/30 bg-danger/10 p-4 text-sm text-danger"
    >
      {message}
      <button type="button" onClick={onRetry} className={smallButton}>
        Try again
      </button>
    </div>
  );
}
