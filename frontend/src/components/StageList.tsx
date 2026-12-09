import { Badge } from "@/components/ui/badge";
import type { Stage } from "@/types/api";

export function StageList({ stages }: { stages: Stage[] }) {
  if (!stages.length) return null;
  return (
    <ol className="divide-y rounded-md border text-sm">
      {stages.map((s) => (
        <li key={s.name} className="space-y-1 px-3 py-2">
          <div className="flex items-center justify-between gap-2">
            <span className="font-medium capitalize">{s.name}</span>
            <span className="flex items-center gap-2 text-xs text-muted-foreground">
              {s.model && <span>{s.model}</span>}
              {s.seconds !== undefined && <span>{s.seconds.toFixed(2)} s</span>}
              {s.rtf !== undefined && <span>RTF {s.rtf}</span>}
              <Badge variant={s.status === "failed" ? "destructive" : s.status === "succeeded" ? "secondary" : "outline"}>
                {s.status}
              </Badge>
            </span>
          </div>
          {s.output && <pre className="overflow-x-auto text-xs text-muted-foreground">{JSON.stringify(s.output)}</pre>}
          {s.warnings.map((w) => (
            <p key={w} className="text-xs text-amber-600 dark:text-amber-400">
              ⚠ {w}
            </p>
          ))}
          {s.error && <p className="text-xs text-destructive">{s.error}</p>}
        </li>
      ))}
    </ol>
  );
}
