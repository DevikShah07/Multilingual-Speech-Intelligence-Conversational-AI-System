import { useCallback, useEffect, useState, type FormEvent } from "react";
import { Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Badge } from "@/components/ui/badge";
import { MicRecorder } from "@/components/MicRecorder";
import { StageList } from "@/components/StageList";
import { Waveform } from "@/components/Waveform";
import { useAudioUrl } from "@/hooks/useAudioUrl";
import { api } from "@/services/api";
import { useSelection } from "@/store/selection";
import type { Job, ProcessConfig, Recording, SpeechRegion } from "@/types/api";
import { cn } from "@/lib/utils";

const ACCEPT = ".wav,.mp3,.m4a,.flac,.mp4,.mkv,.webm,.mov";
const MODELS = ["tiny", "base", "small", "medium", "large-v3", "large-v3-turbo"];
const DEFAULT_CFG: ProcessConfig = {
  asr: { model: "small", device: "cpu", compute_type: "int8", language: null, multilingual: true, beam_size: 5,
         batch_size: 1, word_timestamps: true },
  vad: { threshold: 0.5, min_speech_ms: 250, min_silence_ms: 300, speech_pad_ms: 200 },
  vad_enabled: true,
  normalize: false,
  noise_reduction: false,
  diarization: false,
  speakers: { num_speakers: null, min_speakers: null, max_speakers: null },
};
const select = "h-9 w-full rounded-md border bg-transparent px-2 text-sm";

export default function AudioPlayground() {
  const { recordingId, select: choose } = useSelection();
  const [recordings, setRecordings] = useState<Recording[]>([]);
  const [file, setFile] = useState<File | null>(null);
  const [consent, setConsent] = useState(false);
  const [cfg, setCfg] = useState<ProcessConfig>(DEFAULT_CFG);
  const [job, setJob] = useState<Job | null>(null);
  const [regions, setRegions] = useState<SpeechRegion[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [audioKey, setAudioKey] = useState(0);
  const original = useAudioUrl(recordingId, "original");
  const processed = useAudioUrl(recordingId, "processed", audioKey);

  const refresh = useCallback(() => api.listRecordings().then(setRecordings, (e) => setError(e.message)), []);
  useEffect(() => {
    refresh();
  }, [refresh]);

  // speech regions from the last finished transcript of the selected recording
  useEffect(() => {
    setRegions(null);
    setJob(null);
    if (recordingId) api.transcript(recordingId).then((t) => setRegions(t.data.speech_segments), () => {});
  }, [recordingId]);

  // poll the running job
  useEffect(() => {
    if (!job || job.status === "succeeded" || job.status === "failed") return;
    const t = setTimeout(() => api.job(job.id).then(setJob, (e) => setError(e.message)), 1000);
    return () => clearTimeout(t);
  }, [job]);
  useEffect(() => {
    if (job?.status === "succeeded" && job.recording_id) {
      setAudioKey((k) => k + 1);
      api.transcript(job.recording_id).then((t) => setRegions(t.data.speech_segments), () => {});
    }
  }, [job?.status, job?.recording_id]);

  async function upload(f: File) {
    setBusy(true);
    setError(null);
    try {
      const rec = await api.upload(f, consent);
      setFile(null);
      await refresh();
      choose(rec.id);
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (file) await upload(file);
    (e.target as HTMLFormElement).reset();
  }

  async function remove(id: string) {
    if (!confirm("Delete this recording, its transcript and files permanently?")) return;
    await api.deleteRecording(id).catch((e) => setError(e.message));
    if (id === recordingId) choose(null);
    await refresh();
  }

  async function process() {
    if (!recordingId) return;
    setError(null);
    try {
      setJob(await api.process(recordingId, cfg));
    } catch (err) {
      setError((err as Error).message);
    }
  }

  const setAsr = (p: Partial<ProcessConfig["asr"]>) => setCfg((c) => ({ ...c, asr: { ...c.asr, ...p } }));
  const running = job && (job.status === "queued" || job.status === "running");

  return (
    <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)]">
      <div className="space-y-6">
        <Card>
          <CardHeader>
            <CardTitle>Add audio</CardTitle>
          </CardHeader>
          <CardContent>
            <form onSubmit={submit} className="space-y-4">
              <label className="flex items-start gap-2 text-sm">
                <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} className="mt-1" />
                All speakers in this recording consented to it being processed.
              </label>
              <Input type="file" accept={ACCEPT} onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
              <div className="flex flex-wrap gap-2">
                <Button type="submit" disabled={!file || !consent || busy}>
                  {busy ? "Uploading…" : "Upload file"}
                </Button>
                {consent && <MicRecorder onRecorded={upload} />}
              </div>
            </form>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle>Recordings</CardTitle>
          </CardHeader>
          <CardContent>
            {recordings.length === 0 ? (
              <p className="text-sm text-muted-foreground">No recordings yet.</p>
            ) : (
              <ul className="divide-y">
                {recordings.map((r) => (
                  <li key={r.id} className="flex items-center justify-between gap-2 py-1">
                    <button
                      onClick={() => choose(r.id)}
                      className={cn("min-w-0 flex-1 rounded-md px-2 py-1 text-left text-sm hover:bg-accent",
                                    r.id === recordingId && "bg-accent")}
                    >
                      <div className="truncate font-medium">{r.filename}</div>
                      <div className="text-xs text-muted-foreground">
                        {(r.size_bytes / 1048576).toFixed(2)} MB
                        {r.audio_meta ? ` · ${Number(r.audio_meta.duration_s).toFixed(1)} s · ${r.audio_meta.sample_rate} Hz · ${r.audio_meta.channels} ch` : ""}
                      </div>
                    </button>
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

      <div className="space-y-6">
        <Card>
          <CardHeader>
            <CardTitle>Processing settings</CardTitle>
          </CardHeader>
          <CardContent className="grid gap-4 sm:grid-cols-2">
            <div className="space-y-1">
              <Label htmlFor="model">ASR model (faster-whisper)</Label>
              <select id="model" className={select} value={cfg.asr.model} onChange={(e) => setAsr({ model: e.target.value })}>
                {MODELS.map((m) => <option key={m}>{m}</option>)}
              </select>
            </div>
            <div className="space-y-1">
              <Label htmlFor="lang">Language</Label>
              <select id="lang" className={select} value={cfg.asr.language ?? ""}
                      onChange={(e) => setAsr({ language: (e.target.value || null) as ProcessConfig["asr"]["language"] })}>
                <option value="">Auto-detect</option>
                <option value="en">English</option>
                <option value="hi">Hindi</option>
                <option value="gu">Gujarati</option>
              </select>
            </div>
            <div className="space-y-1">
              <Label htmlFor="precision">Device / precision</Label>
              <select id="precision" className={select} value={`${cfg.asr.device}:${cfg.asr.compute_type}`}
                      onChange={(e) => {
                        const [device, compute_type] = e.target.value.split(":");
                        setAsr({ device: device as "cpu" | "cuda", compute_type });
                      }}>
                <option value="cpu:int8">CPU · INT8</option>
                <option value="cpu:float32">CPU · FP32</option>
                <option value="cuda:float16">GPU · FP16</option>
                <option value="cuda:int8_float16">GPU · INT8</option>
              </select>
            </div>
            <div className="space-y-1">
              <Label htmlFor="beam">Beam size: {cfg.asr.beam_size}</Label>
              <input id="beam" type="range" min={1} max={10} value={cfg.asr.beam_size} className="w-full"
                     onChange={(e) => setAsr({ beam_size: +e.target.value })} />
            </div>
            <div className="space-y-1">
              <Label htmlFor="vadt">VAD threshold: {cfg.vad.threshold.toFixed(2)}</Label>
              <input id="vadt" type="range" min={0.1} max={0.9} step={0.05} value={cfg.vad.threshold} className="w-full"
                     onChange={(e) => setCfg((c) => ({ ...c, vad: { ...c.vad, threshold: +e.target.value } }))} />
            </div>
            <div className="space-y-1">
              <Label htmlFor="batch">Batch size: {cfg.asr.batch_size}</Label>
              <input id="batch" type="range" min={1} max={16} value={cfg.asr.batch_size} className="w-full"
                     onChange={(e) => setAsr({ batch_size: +e.target.value })} />
            </div>
            <div className="space-y-2 text-sm sm:col-span-2">
              {([
                ["vad_enabled", "Voice activity detection (skip silence, keep original timestamps)"],
                ["normalize", "Loudness normalisation"],
                ["noise_reduction", "Noise reduction (may remove quiet speech)"],
              ] as const).map(([k, label]) => (
                <label key={k} className="flex items-center gap-2">
                  <input type="checkbox" checked={cfg[k]} onChange={(e) => setCfg((c) => ({ ...c, [k]: e.target.checked }))} />
                  {label}
                </label>
              ))}
              <label className="flex items-center gap-2">
                <input type="checkbox" checked={cfg.asr.multilingual} disabled={cfg.asr.language !== null}
                       onChange={(e) => setAsr({ multilingual: e.target.checked })} />
                Re-detect language per segment (code-mixed audio)
              </label>
              <div className="flex flex-wrap items-center gap-3">
                <label className="flex items-center gap-2">
                  <input type="checkbox" checked={cfg.diarization}
                         onChange={(e) => setCfg((c) => ({ ...c, diarization: e.target.checked }))} />
                  Speaker diarization (pyannote, CPU)
                </label>
                {cfg.diarization && (
                  <label className="flex items-center gap-2">
                    Speakers
                    <Input type="number" min={1} max={20} placeholder="auto" className="h-8 w-20"
                           value={cfg.speakers.num_speakers ?? ""}
                           onChange={(e) => setCfg((c) => ({ ...c, speakers: { ...c.speakers,
                             num_speakers: e.target.value ? Math.max(1, Math.min(20, +e.target.value)) : null } }))} />
                  </label>
                )}
              </div>
            </div>
            <div className="flex items-center gap-3 sm:col-span-2">
              <Button onClick={process} disabled={!recordingId || !!running}>
                {running ? "Processing…" : "Process recording"}
              </Button>
              {job && <Badge variant={job.status === "failed" ? "destructive" : "secondary"}>{job.status}</Badge>}
              {!recordingId && <span className="text-sm text-muted-foreground">Select a recording first.</span>}
            </div>
            {error && <p role="alert" className="text-sm text-destructive sm:col-span-2">{error}</p>}
            {job?.error && <p className="text-sm text-destructive sm:col-span-2">{job.error}</p>}
            <div className="sm:col-span-2">
              <StageList stages={job?.stages ?? []} />
            </div>
          </CardContent>
        </Card>
        {recordingId && (
          <Card>
            <CardHeader>
              <CardTitle>Audio</CardTitle>
            </CardHeader>
            <CardContent className="space-y-6">
              <Waveform url={original} label="Original" />
              <Waveform url={processed} label="Processed (16 kHz mono)" regions={regions} />
            </CardContent>
          </Card>
        )}
      </div>
    </div>
  );
}
