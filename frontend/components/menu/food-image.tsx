"use client";

import Image from "next/image";
import { useState } from "react";

import { DishIcon } from "@/components/ui/icons";
import { cn } from "@/lib/cn";

type Props = { src: string | null; alt: string; sizes: string; className?: string };

/** Fills its box with the photo, or with a drawing when there is none or it fails to load. */
export function FoodImage({ src, alt, sizes, className }: Props) {
  const [failed, setFailed] = useState<string>();
  return (
    <div className={cn("relative overflow-hidden bg-accent/10", className)}>
      {src && src !== failed ? (
        <Image
          src={src}
          alt={alt}
          fill
          sizes={sizes}
          // The photos are already small and served by Cloudflare.
          unoptimized
          className="object-cover"
          onError={() => setFailed(src)}
        />
      ) : (
        <DishIcon className="absolute inset-0 m-auto size-1/3 max-h-24 max-w-24 text-accent/50" />
      )}
    </div>
  );
}
