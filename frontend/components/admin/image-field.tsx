"use client";

import { useId, useState, type ChangeEvent } from "react";

import { FoodImage } from "@/components/menu/food-image";
import { IMAGE_ACCEPT, imageProblem } from "@/lib/schemas";

type Props = {
  /** The photo that is already saved. */
  current: string | null;
  file: File | null;
  onChange: (file: File | null) => void;
};

export function ImageField({ current, file, onChange }: Props) {
  const id = useId();
  const [preview, setPreview] = useState<string | null>(null);
  const [problem, setProblem] = useState<string>();

  function choose(event: ChangeEvent<HTMLInputElement>) {
    const chosen = event.target.files?.[0];
    if (!chosen) return;
    const found = imageProblem(chosen);
    setProblem(found);
    setPreview(null);
    onChange(found ? null : chosen);
    if (found) {
      event.target.value = "";
      return;
    }
    const reader = new FileReader();
    reader.onload = () => setPreview(String(reader.result));
    reader.readAsDataURL(chosen);
  }

  return (
    <div className="flex flex-wrap items-center gap-4">
      <FoodImage
        src={file ? preview : current}
        alt=""
        sizes="8rem"
        className="aspect-4/3 w-32 shrink-0 rounded-xl"
      />
      <div className="min-w-0 flex-1">
        <label htmlFor={id} className="text-sm font-bold">
          {current ? "Replace the photo" : "Photo"}
        </label>
        <input
          id={id}
          type="file"
          accept={IMAGE_ACCEPT}
          onChange={choose}
          aria-describedby={`${id}-help`}
          aria-invalid={problem ? true : undefined}
          className="mt-1.5 block w-full text-sm text-muted file:mr-3 file:cursor-pointer file:rounded-lg file:border file:border-solid file:border-border file:bg-surface file:px-3 file:py-1.5 file:font-semibold file:text-foreground"
        />
        <p
          id={`${id}-help`}
          className={problem ? "mt-1.5 text-sm text-danger" : "mt-1.5 text-sm text-muted"}
        >
          {problem ?? "JPEG, PNG or WebP, up to 2 MB. It is uploaded when you save."}
        </p>
      </div>
    </div>
  );
}
