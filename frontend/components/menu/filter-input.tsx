"use client";

import { useEffect, useEffectEvent, useState, type ComponentProps } from "react";

import { InputField } from "@/components/ui/fields";

type Props = Omit<ComponentProps<typeof InputField>, "value" | "onChange"> & {
  /** The value from the URL. */
  value: string;
  onCommit: (value: string) => void;
};

const PAUSE_MS = 350;

/** A text filter that is applied shortly after the typing stops. */
export function FilterInput({ value, onCommit, ...props }: Props) {
  const [text, setText] = useState(value);
  const [seen, setSeen] = useState(value);
  const [focused, setFocused] = useState(false);

  // The URL changed without typing, for example by "Clear filters" or the back button.
  if (value !== seen) {
    setSeen(value);
    if (!focused) setText(value);
  }

  const commit = useEffectEvent(onCommit);
  useEffect(() => {
    const next = text.trim();
    if (next === value) return;
    const timer = setTimeout(() => commit(next), PAUSE_MS);
    return () => clearTimeout(timer);
  }, [text, value]);

  return (
    <InputField
      {...props}
      value={text}
      onChange={(event) => setText(event.target.value)}
      onFocus={() => setFocused(true)}
      onBlur={() => setFocused(false)}
    />
  );
}
