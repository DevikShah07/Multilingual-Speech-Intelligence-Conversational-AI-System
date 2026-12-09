import { useEffect, useRef, useState } from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { useAudioUrl } from "@/hooks/useAudioUrl";
import { api } from "@/services/api";
import { useSelection } from "@/store/selection";
import { fmtTime } from "@/lib/time";
import { speakerColor, speakerName } from "@/lib/speakers";
import { cn } from "@/lib/utils";
import type { Analytics, Recording, Transcript } from "@/types/api";

const num = (v: number | null | undefined, unit = "") => (v === null || v === undefined ? "–" : `${v}${unit}`);

// Phase 3: measured acoustic / conversation analytics. LLM content analytics (summary, topics, sentiment) arrive in Phase 4.
export default function SpeechAnalytics() {
  const { recordingId, select } = useSelection();
  const [recordings, setRecordings] = useState<Recording[]>([]);
  const [a, setA] = useState<Analytics | null>(null);
  const [tr, setTr] = useState<Transcript | null>(null);
  const [error, setError] = useState<string | null>(null);
  const audio = useRef<HTMLAudioElement>(null);
  const url = useAudioUrl(recordingId, "original");

  useEffect(() => {
    api.listRecordings().then(setRecordings, (e) => setError(e.message));
  }, []);
  useEffect(() => {
    setA(null);
    setTr(null);
    setError(null);
    if (!recordingId) return;
    api.analytics(recordingId).then(setA, (e) => setError(e.message));
    api.transcript(recordingId).then(setTr, () => {});
  }, [recordingId]);

  const seek = (t: number) => {
    if (!audio.current) return;
    audio.current.currentTime = t;
    audio.current.play();
  };

  const ac = a?.acoustic;
  const speakers = ac ? Object.entries(ac.speakers).sort(([x], [y]) => x.localeCompare(y)) : [];
  const turns = tr?.data.speaker_turns ?? tr?.data.segments.map((s) => ({ ...s, speaker: s.speaker ?? "UNKNOWN" })) ?? [];

  return (
    <div className="space-y-6">
      <select aria-label="Recording" className="h-9 min-w-64 rounded-md border bg-transparent px-2 text-sm"
              value={recordingId ?? ""} onChange={(e) => select(e.target.value || null)}>
        <option value="">Select a recording…</option>
        {recordings.map((r) => <option key={r.id} value={r.id}>{r.filename}</option>)}
      </select>
      {error && <p role="alert" className="text-sm text-destructive">{error}</p>}
      {url && <audio ref={audio} src={url} controls className="w-full" />}

      {ac && (
        <>
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[
              ["Duration", fmtTime(ac.duration_s)],
              ["Silence", `${ac.silence_s} s (${(ac.silence_ratio * 100).toFixed(1)}%)`],
              ["Pauses ≥ " + ac.pauses.min_pause_s + " s", `${ac.pauses.count} · ${ac.pauses.per_minute}/min · avg ${ac.pauses.mean_s} s`],
              ["Overlapping speech", `${ac.overlap.total_s} s in ${ac.overlap.regions.length} regions`],
            ].map(([k, v]) => (
              <Card key={k}>
                <CardContent className="space-y-1 pt-6">
                  <div className="text-xs text-muted-foreground">{k}</div>
                  <div className="text-lg font-semibold">{v}</div>
                </CardContent>
              </Card>
            ))}
          </div>

          <Card>
            <CardHeader><CardTitle>Speaking time</CardTitle></CardHeader>
            <CardContent className="space-y-3">
              {!ac.diarized && <p className="text-xs text-muted-foreground">Not diarized: all speech is counted as one speaker. Enable diarization in Audio Playground.</p>}
              <div className="flex h-6 w-full overflow-hidden rounded-md border" role="img" aria-label="Speaking ratio">
                {speakers.map(([spk, s]) => (
                  <div key={spk} className={cn("h-full border-r", speakerColor(spk))} style={{ width: `${s.talk_share * 100}%` }}
                       title={`${speakerName(spk, a!.speaker_names)}: ${(s.talk_share * 100).toFixed(1)}%`} />
                ))}
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-sm">
                  <thead className="text-left text-xs text-muted-foreground">
                    <tr>{["Speaker", "Talk time", "Share", "Talk:listen", "Turns", "Words", "WPM", "Pitch f0 median ± sd", "Energy mean ± sd"].map((h) => <th key={h} className="py-1 pr-4 font-normal">{h}</th>)}</tr>
                  </thead>
                  <tbody>
                    {speakers.map(([spk, s]) => (
                      <tr key={spk} className="border-t">
                        <td className="py-1 pr-4"><span className={cn("rounded border px-2 py-0.5 text-xs", speakerColor(spk))}>{speakerName(spk, a!.speaker_names)}</span></td>
                        <td className="pr-4">{s.talk_time_s} s</td>
                        <td className="pr-4">{(s.talk_share * 100).toFixed(1)}%</td>
                        <td className="pr-4">{num(s.talk_to_listen_ratio)}</td>
                        <td className="pr-4">{s.turns}</td>
                        <td className="pr-4">{s.words}</td>
                        <td className="pr-4">{num(s.words_per_minute)}</td>
                        <td className="pr-4">{num(s.f0_median_hz, " Hz")} ± {num(s.f0_std_hz)}</td>
                        <td className="pr-4">{num(s.energy_mean_db, " dB")} ± {num(s.energy_std_db)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle>Conversation timeline</CardTitle></CardHeader>
            <CardContent className="space-y-1">
              {speakers.map(([spk]) => (
                <div key={spk} className="flex items-center gap-2">
                  <span className="w-28 truncate text-xs">{speakerName(spk, a!.speaker_names)}</span>
                  <div className="relative h-5 flex-1 rounded bg-muted/50">
                    {turns.filter((t) => t.speaker === spk).map((t, i) => (
                      <button key={i} onClick={() => seek(t.start)} title={`${fmtTime(t.start)}–${fmtTime(t.end)}`}
                              aria-label={`Play ${speakerName(spk, a!.speaker_names)} at ${fmtTime(t.start)}`}
                              className={cn("absolute top-0 h-full rounded-sm border", speakerColor(spk))}
                              style={{ left: `${(t.start / ac.duration_s) * 100}%`, width: `${Math.max(((t.end - t.start) / ac.duration_s) * 100, 0.3)}%` }} />
                    ))}
                  </div>
                </div>
              ))}
              <div className="flex items-center gap-2">
                <span className="w-28 text-xs text-muted-foreground">Overlap</span>
                <div className="relative h-3 flex-1 rounded bg-muted/50">
                  {ac.overlap.regions.map((r, i) => (
                    <button key={i} onClick={() => seek(r.start)} aria-label={`Play overlap at ${fmtTime(r.start)}`}
                            className="absolute top-0 h-full rounded-sm bg-red-500/60"
                            style={{ left: `${(r.start / ac.duration_s) * 100}%`, width: `${Math.max(((r.end - r.start) / ac.duration_s) * 100, 0.3)}%` }} />
                  ))}
                </div>
              </div>
            </CardContent>
          </Card>

          <Card>
            <CardHeader><CardTitle>Possible interruptions ({ac.possible_interruptions.length})</CardTitle></CardHeader>
            <CardContent>
              {ac.possible_interruptions.length === 0 ? <p className="text-sm text-muted-foreground">None detected.</p> : (
                <ul className="divide-y text-sm">
                  {ac.possible_interruptions.map((x, i) => (
                    <li key={i}>
                      <button className="w-full py-1 text-left hover:underline" onClick={() => seek(x.time)}>
                        {fmtTime(x.time)} · {speakerName(x.by, a!.speaker_names)} started while {speakerName(x.of, a!.speaker_names)} was speaking ({x.overlap_s} s overlap)
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>
          <ul className="list-disc pl-5 text-xs text-muted-foreground">{ac.notes.map((n) => <li key={n}>{n}</li>)}</ul>
          <p className="text-xs text-muted-foreground">Summary, topics, action items and transcript-based sentiment are added in Phase 4.</p>
        </>
      )}
    </div>
  );
}
