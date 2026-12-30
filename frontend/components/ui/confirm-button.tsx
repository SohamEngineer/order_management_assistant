"use client";

import { useState } from "react";

import { smallButton } from "./button-styles";

type Props = {
  label: string;
  /** Names the item for screen readers, for example "Delete Starters". */
  description: string;
  question: string;
  confirmLabel: string;
  disabled?: boolean;
  onConfirm: () => void;
};

/** Asks once more, in place, before something that is hard to undo. */
export function ConfirmButton(props: Props) {
  const [asking, setAsking] = useState(false);

  if (!asking) {
    return (
      <button
        type="button"
        aria-label={props.description}
        disabled={props.disabled}
        onClick={() => setAsking(true)}
        className={smallButton}
      >
        {props.label}
      </button>
    );
  }
  return (
    <span role="group" aria-label={props.question} className="flex flex-wrap items-center gap-2">
      <span className="text-sm font-semibold">{props.question}</span>
      <button
        type="button"
        onClick={() => {
          setAsking(false);
          props.onConfirm();
        }}
        className="rounded-lg bg-rose-700 px-3 py-1.5 text-sm font-semibold text-white transition hover:bg-rose-800"
      >
        {props.confirmLabel}
      </button>
      {/* Focused first, so pressing Enter twice does not confirm by accident. */}
      <button type="button" autoFocus onClick={() => setAsking(false)} className={smallButton}>
        Cancel
      </button>
    </span>
  );
}
