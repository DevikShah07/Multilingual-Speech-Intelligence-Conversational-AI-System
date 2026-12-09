import { useEffect, useRef, useState } from "react";
import type { SpeechRegion } from "@/types/api";
import { fmtTime } from "@/lib/time";

interface Props {
  url: string | null;
  label: string;
  regions?: SpeechRegion[] | null;
}

const BARS = 600;

/** Waveform (peak per bar) with VAD speech regions, a playhead, click-to-seek and native audio controls. */
export function Waveform({ url, label, regions }: Props) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const audio = useRef<HTMLAudioElement>(null);
  const [peaks, setPeaks] = useState<Float32Array | null>(null);
  const [duration, setDuration] = useState(0);
  const [time, setTime] = useState(0);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setPeaks(null);
    setError(null);
    if (!url) return;
    let cancelled = false;
    (async () => {
      try {
        const buf = await (await fetch(url)).arrayBuffer();
        const ctx = new AudioContext();
        const audioBuf = await ctx.decodeAudioData(buf);
        await ctx.close();
        const data = audioBuf.getChannelData(0);
        const step = Math.max(1, Math.floor(data.length / BARS));
        const p = new Float32Array(BARS);
        for (let i = 0; i < BARS; i++) {
          let m = 0;
          for (let j = i * step; j < Math.min((i + 1) * step, data.length); j++) m = Math.max(m, Math.abs(data[j]));
          p[i] = m;
        }
        if (!cancelled) {
          setPeaks(p);
          setDuration(audioBuf.duration);
        }
      } catch {
        if (!cancelled) setError("The browser cannot decode this file for the waveform; playback may still work.");
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [url]);

  useEffect(() => {
    const c = canvas.current;
    if (!c || !peaks) return;
    const { width, height } = c;
    const g = c.getContext("2d")!;
    const css = getComputedStyle(c);
    g.clearRect(0, 0, width, height);
    if (regions && duration) {
      g.fillStyle = css.getPropertyValue("--speech").trim() || "rgba(34,197,94,0.25)";
      for (const r of regions) g.fillRect((r.start / duration) * width, 0, ((r.end - r.start) / duration) * width, height);
    }
    g.fillStyle = css.color;
    const bw = width / peaks.length;
    peaks.forEach((v, i) => {
      const h = Math.max(1, v * height * 0.95);
      g.fillRect(i * bw, (height - h) / 2, Math.max(1, bw - 0.5), h);
    });
    if (duration) {
      g.fillStyle = "rgb(239,68,68)";
      g.fillRect((time / duration) * width, 0, 2, height);
    }
  }, [peaks, regions, duration, time]);

  function seek(e: React.MouseEvent<HTMLCanvasElement>) {
    if (!audio.current || !duration) return;
    const rect = e.currentTarget.getBoundingClientRect();
    audio.current.currentTime = ((e.clientX - rect.left) / rect.width) * duration;
  }

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between text-xs text-muted-foreground">
        <span>{label}</span>
        <span>
          {fmtTime(time)} / {fmtTime(duration)}
          {regions ? ` · ${regions.length} speech region${regions.length === 1 ? "" : "s"} (green)` : ""}
        </span>
      </div>
      {url ? (
        <>
          <canvas
            ref={canvas}
            width={1200}
            height={120}
            onClick={seek}
            role="img"
            aria-label={`${label} waveform`}
            className="h-24 w-full cursor-pointer rounded-md border bg-muted/40 text-foreground/70 [--speech:rgba(34,197,94,0.28)]"
          />
          {error && <p className="text-xs text-muted-foreground">{error}</p>}
          <audio ref={audio} src={url} controls className="w-full" onTimeUpdate={(e) => setTime(e.currentTarget.currentTime)} />
        </>
      ) : (
        <p className="text-sm text-muted-foreground">Not available yet.</p>
      )}
    </div>
  );
}
