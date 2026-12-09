import { useEffect, useState } from "react";
import { api } from "@/services/api";

/** Object URL for a recording's audio, or null while loading / when it does not exist yet. */
export function useAudioUrl(recordingId: string | null, kind: "original" | "processed", reloadKey = 0) {
  const [url, setUrl] = useState<string | null>(null);
  useEffect(() => {
    if (!recordingId) return;
    let objectUrl: string | null = null;
    let cancelled = false;
    api.blob(`/api/recordings/${recordingId}/audio?kind=${kind}`).then(
      (b) => {
        if (cancelled) return;
        objectUrl = URL.createObjectURL(b);
        setUrl(objectUrl);
      },
      () => !cancelled && setUrl(null),
    );
    return () => {
      cancelled = true;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
      setUrl(null);
    };
  }, [recordingId, kind, reloadKey]);
  return url;
}
