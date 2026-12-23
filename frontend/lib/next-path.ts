/** Only allow paths on this site, so `?next=` cannot send people to another website. */
export function safeNextPath(next: string | null, fallback = "/profile") {
  if (!next?.startsWith("/") || next.startsWith("//") || next.includes("\\")) return fallback;
  return next;
}
