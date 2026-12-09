import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { api } from "@/services/api";
import type { Recording } from "@/types/api";

const ACCEPT = ".wav,.mp3,.m4a,.flac,.mp4,.mkv,.webm,.mov";

// Phase 1: upload, list and delete. Processing controls (model, language, beam, VAD, diarization) arrive in Phase 2.
export default function AudioPlayground() {
  const [recordings, setRecordings] = useState<Recording[]>([]);
  const [file, setFile] = useState<File | null>(null);
  const [consent, setConsent] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const refresh = useCallback(() => api.listRecordings().then(setRecordings, (e) => setError(e.message)), []);
  useEffect(() => {
    refresh();
  }, [refresh]);

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (!file) return;
    setBusy(true);
    setError(null);
    try {
      await api.upload(file, consent);
      setFile(null);
      (e.target as HTMLFormElement).reset();
      await refresh();
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function remove(id: string) {
    if (!confirm("Delete this recording and its files permanently?")) return;
    await api.deleteRecording(id).catch((e) => setError(e.message));
    await refresh();
  }

  return (
    <div className="grid gap-6 lg:grid-cols-2">
      <Card>
        <CardHeader>
          <CardTitle>Upload audio or video</CardTitle>
        </CardHeader>
        <CardContent>
          <form onSubmit={submit} className="space-y-4">
            <Input type="file" accept={ACCEPT} onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
            <label className="flex items-start gap-2 text-sm">
              <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} className="mt-1" />
              All speakers in this recording consented to it being processed.
            </label>
            {error && (
              <p role="alert" className="text-sm text-destructive">
                {error}
              </p>
            )}
            <Button type="submit" disabled={!file || !consent || busy}>
              {busy ? "Uploading…" : "Upload"}
            </Button>
          </form>
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>Your recordings</CardTitle>
        </CardHeader>
        <CardContent>
          {recordings.length === 0 ? (
            <p className="text-sm text-muted-foreground">No recordings yet.</p>
          ) : (
            <ul className="divide-y">
              {recordings.map((r) => (
                <li key={r.id} className="flex items-center justify-between gap-2 py-2 text-sm">
                  <div className="min-w-0">
                    <div className="truncate font-medium">{r.filename}</div>
                    <div className="text-xs text-muted-foreground">
                      {(r.size_bytes / 1048576).toFixed(2)} MB · {new Date(r.created_at).toLocaleString()}
                    </div>
                  </div>
                  <Button variant="ghost" size="icon" aria-label={`Delete ${r.filename}`} onClick={() => remove(r.id)}>
                    <Trash2 />
                  </Button>
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
