import { useRef, useState } from "react";
import { Mic, Square } from "lucide-react";
import { Button } from "@/components/ui/button";

/** Records from the microphone with MediaRecorder and hands back a File (webm/opus in Chromium). */
export function MicRecorder({ onRecorded }: { onRecorded: (f: File) => void }) {
  const rec = useRef<MediaRecorder | null>(null);
  const [recording, setRecording] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function start() {
    setError(null);
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const r = new MediaRecorder(stream);
      const chunks: Blob[] = [];
      r.ondataavailable = (e) => chunks.push(e.data);
      r.onstop = () => {
        stream.getTracks().forEach((t) => t.stop());
        const type = r.mimeType || "audio/webm";
        onRecorded(new File(chunks, `mic-${new Date().toISOString().replace(/[:.]/g, "-")}.webm`, { type }));
      };
      r.start();
      rec.current = r;
      setRecording(true);
    } catch (e) {
      setError(`Microphone unavailable: ${(e as Error).message}`);
    }
  }

  function stop() {
    rec.current?.stop();
    setRecording(false);
  }

  return (
    <div className="space-y-1">
      <Button type="button" variant={recording ? "destructive" : "outline"} onClick={recording ? stop : start}>
        {recording ? <Square /> : <Mic />}
        {recording ? "Stop recording" : "Record microphone"}
      </Button>
      {error && <p className="text-xs text-destructive">{error}</p>}
    </div>
  );
}
