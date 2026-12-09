import { useEffect, useMemo, useRef, useState } from "react";
import { Download, Play } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { useAudioUrl } from "@/hooks/useAudioUrl";
import { fmtTime } from "@/lib/time";
import { api, download } from "@/services/api";
import { useSelection } from "@/store/selection";
import type { Recording, Segment, Transcript } from "@/types/api";
import { cn } from "@/lib/utils";

const LANG: Record<string, string> = { en: "English", hi: "Hindi", gu: "Gujarati" };

export default function TranscriptStudio() {
  const { recordingId, select } = useSelection();
  const [recordings, setRecordings] = useState<Recording[]>([]);
  const [tr, setTr] = useState<Transcript | null>(null);
  const [edits, setEdits] = useState<Record<number, string>>({});
  const [query, setQuery] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [time, setTime] = useState(0);
  const [showWords, setShowWords] = useState(false);
  const audio = useRef<HTMLAudioElement>(null);
  const stopAt = useRef<number | null>(null);
  const url = useAudioUrl(recordingId, "original");

  useEffect(() => {
    api.listRecordings().then(setRecordings, (e) => setError(e.message));
  }, []);
  useEffect(() => {
    setTr(null);
    setEdits({});
    setError(null);
    if (recordingId) api.transcript(recordingId).then(setTr, (e) => setError(e.message));
  }, [recordingId]);

  const segments = useMemo(() => {
    const q = query.trim().toLowerCase();
    return (tr?.data.segments ?? []).filter((s) => !q || s.text.toLowerCase().includes(q));
  }, [tr, query]);

  function play(s: Segment) {
    if (!audio.current) return;
    audio.current.currentTime = s.start;
    stopAt.current = s.end;
    audio.current.play();
  }

  function onTime(e: React.SyntheticEvent<HTMLAudioElement>) {
    const t = e.currentTarget.currentTime;
    setTime(t);
    if (stopAt.current !== null && t >= stopAt.current) {
      e.currentTarget.pause();
      stopAt.current = null;
    }
  }

  async function save() {
    if (!tr || !recordingId) return;
    try {
      const segs = Object.entries(edits).map(([id, text]) => ({ id: +id, text }));
      setTr(await api.editTranscript(recordingId, tr.version, segs));
      setEdits({});
    } catch (e) {
      setError((e as Error).message);
    }
  }

  const dirty = Object.keys(edits).length > 0;
  const d = tr?.data;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-3">
        <select
          aria-label="Recording"
          className="h-9 min-w-64 rounded-md border bg-transparent px-2 text-sm"
          value={recordingId ?? ""}
          onChange={(e) => select(e.target.value || null)}
        >
          <option value="">Select a recording…</option>
          {recordings.map((r) => <option key={r.id} value={r.id}>{r.filename}</option>)}
        </select>
        {d && (
          <>
            <Badge variant="secondary">
              {d.language ? LANG[d.language] ?? d.language : "unknown language"}
              {d.language_probability !== null ? ` (p=${d.language_probability})` : ""}
            </Badge>
            <Badge variant="outline">v{tr!.version}</Badge>
            <div className="ml-auto flex flex-wrap gap-2">
              {(["json", "txt", "srt", "vtt"] as const).map((f) => (
                <Button key={f} variant="outline" size="sm"
                        onClick={() => download(`/api/transcripts/${recordingId}/export?format=${f}`, `transcript.${f}`).catch((e) => setError(e.message))}>
                  <Download /> {f.toUpperCase()}
                </Button>
              ))}
            </div>
          </>
        )}
      </div>
      {error && <p role="alert" className="text-sm text-destructive">{error}</p>}

      {url && <audio ref={audio} src={url} controls className="w-full" onTimeUpdate={onTime} />}

      {d && (
        <Card>
          <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-3">
            <CardTitle>Segments ({d.segments.length})</CardTitle>
            <div className="flex flex-wrap items-center gap-3">
              <label className="flex items-center gap-2 text-xs">
                <input type="checkbox" checked={showWords} onChange={(e) => setShowWords(e.target.checked)} /> Word timestamps
              </label>
              <Input placeholder="Search transcript" value={query} onChange={(e) => setQuery(e.target.value)} className="w-56" />
              <Button size="sm" disabled={!dirty} onClick={save}>Save edits</Button>
            </div>
          </CardHeader>
          <CardContent>
            <p className="mb-3 text-xs text-muted-foreground">
              Log-prob and no-speech values are raw Whisper decoder statistics, not calibrated confidence.
            </p>
            {d.segments.length === 0 && <p className="text-sm text-muted-foreground">No speech was transcribed.</p>}
            <ul className="divide-y">
              {segments.map((s) => {
                const active = time >= s.start && time < s.end;
                const lowConf = s.avg_logprob < -1 || s.no_speech_prob > 0.6;
                return (
                  <li key={s.id} className={cn("flex gap-3 py-2", active && "bg-accent/60")}>
                    <Button variant="ghost" size="icon" aria-label={`Play ${fmtTime(s.start)}`} onClick={() => play(s)}>
                      <Play />
                    </Button>
                    <div className="min-w-0 flex-1 space-y-1">
                      <div className="flex flex-wrap items-center gap-2 text-xs text-muted-foreground">
                        <span className="font-mono">{fmtTime(s.start)}–{fmtTime(s.end)}</span>
                        {s.speaker && <Badge variant="outline">{d.speaker_names[s.speaker] ?? s.speaker}</Badge>}
                        <span title="average log probability (uncalibrated)">logp {s.avg_logprob.toFixed(2)}</span>
                        <span title="no-speech probability (uncalibrated)">no-speech {s.no_speech_prob.toFixed(2)}</span>
                        {lowConf && <Badge variant="destructive">check</Badge>}
                        {s.edited && <Badge variant="secondary">edited</Badge>}
                      </div>
                      <textarea
                        aria-label={`Segment ${s.id} text`}
                        className="w-full resize-y rounded-md border bg-transparent px-2 py-1 text-sm"
                        rows={Math.max(1, Math.ceil(s.text.length / 110))}
                        value={edits[s.id] ?? s.text}
                        onChange={(e) => setEdits((x) => ({ ...x, [s.id]: e.target.value }))}
                      />
                      {showWords && s.words.length > 0 && (
                        <div className="flex flex-wrap gap-1 text-xs">
                          {s.words.map((w, i) => (
                            <button key={i} title={`${fmtTime(w.start)}–${fmtTime(w.end)} · p=${w.probability}`}
                                    onClick={() => play({ ...s, start: w.start, end: w.end })}
                                    className={cn("rounded px-1 hover:bg-accent", w.probability < 0.5 && "text-destructive")}>
                              {w.word}
                            </button>
                          ))}
                        </div>
                      )}
                    </div>
                  </li>
                );
              })}
            </ul>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
