export function NotBuiltYet({ phase }: { phase: number }) {
  return (
    <div className="rounded-lg border border-dashed p-8 text-sm text-muted-foreground">
      This page is built in Phase {phase} of the implementation plan. Nothing here is mocked in the meantime.
    </div>
  );
}
