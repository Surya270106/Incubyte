import type { CSSProperties } from "react";
import type { EventResponse } from "../../lib/api/types";

const POSTER_PALETTE: ReadonlyArray<readonly [string, string]> = [
  ["#e7e7e3", "#32332f"],
  ["#e5e2dd", "#34322f"],
  ["#e8e6df", "#36352f"],
  ["#e1e4e1", "#303a36"],
  ["#e8e1de", "#3b302c"],
  ["#e3e4e8", "#30343b"],
];

function initials(name: string): string {
  return name
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((word) => word.charAt(0))
    .join("")
    .toUpperCase();
}

function paletteIndex(event: Pick<EventResponse, "id" | "category">): number {
  let hash = 0;
  for (const character of `${event.id}${event.category}`)
    hash = (hash * 31 + character.charCodeAt(0)) | 0;
  return Math.abs(hash) % POSTER_PALETTE.length;
}

export function Poster({
  event,
  className = "",
}: {
  event: Pick<EventResponse, "id" | "category" | "name">;
  className?: string;
}) {
  const [background, ink] = POSTER_PALETTE[paletteIndex(event)];
  return (
    <div
      className={`poster${className ? ` ${className}` : ""}`}
      style={
        { "--poster-bg": background, "--poster-ink": ink } as CSSProperties
      }
      role="img"
      aria-label={`Decorative typographic artwork for ${event.name}`}
    >
      <span>{initials(event.name)}</span>
    </div>
  );
}
