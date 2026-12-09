// Fixed colour per speaker index so a speaker keeps its colour across pages.
const COLORS = [
  "bg-sky-500/15 text-sky-700 dark:text-sky-300 border-sky-500/40",
  "bg-amber-500/15 text-amber-700 dark:text-amber-300 border-amber-500/40",
  "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 border-emerald-500/40",
  "bg-fuchsia-500/15 text-fuchsia-700 dark:text-fuchsia-300 border-fuchsia-500/40",
  "bg-rose-500/15 text-rose-700 dark:text-rose-300 border-rose-500/40",
  "bg-indigo-500/15 text-indigo-700 dark:text-indigo-300 border-indigo-500/40",
];

export function speakerColor(speaker: string | null | undefined): string {
  const n = Number(speaker?.match(/(\d+)$/)?.[1] ?? NaN);
  return Number.isFinite(n) ? COLORS[(n - 1) % COLORS.length] : "bg-muted text-muted-foreground";
}

export const speakerName = (s: string | null | undefined, names: Record<string, string>) =>
  s ? (names[s] ?? s.replace("SPEAKER_", "Speaker ")) : "Unknown speaker";
