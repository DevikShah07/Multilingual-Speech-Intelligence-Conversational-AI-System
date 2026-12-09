export interface ApiErrorBody {
  error: { code: string; message: string; details: unknown };
}
export interface Token {
  access_token: string;
  token_type: string;
}
export interface User {
  id: string;
  email: string;
}
export interface Health {
  status: string;
  database: string;
  integrations: Record<string, boolean>;
}
export interface Recording {
  id: string;
  filename: string;
  size_bytes: number;
  consent: boolean;
  access_scope: string;
  audio_meta: Record<string, unknown> | null;
  created_at: string;
  retention_until: string | null;
}

export interface Stage {
  name: string;
  status: "running" | "succeeded" | "failed";
  input: Record<string, unknown>;
  output?: Record<string, unknown>;
  config: Record<string, unknown>;
  model: string | null;
  seconds?: number;
  rtf?: number;
  error?: string;
  warnings: string[];
}
export interface Job {
  id: string;
  type: string;
  status: "queued" | "running" | "succeeded" | "failed" | "cancelled";
  recording_id: string | null;
  params: Record<string, unknown>;
  stages: Stage[];
  result: Record<string, unknown> | null;
  error: string | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
}
export interface Word {
  start: number;
  end: number;
  word: string;
  probability: number;
}
export interface Segment {
  id: number;
  start: number;
  end: number;
  text: string;
  avg_logprob: number;
  no_speech_prob: number;
  compression_ratio: number;
  words: Word[];
  speaker?: string;
  edited?: boolean;
  original_text?: string;
}
export interface SpeechRegion {
  start: number;
  end: number;
}
export interface TranscriptData {
  language: string | null;
  language_probability: number | null;
  segments: Segment[];
  speech_segments: SpeechRegion[] | null;
  audio: Record<string, unknown>;
  config: Record<string, unknown>;
  speaker_names: Record<string, string>;
}
export interface Transcript {
  recording_id: string;
  version: number;
  data: TranscriptData;
}
export interface ProcessConfig {
  asr: {
    model: string;
    device: "cpu" | "cuda";
    compute_type: string;
    language: "en" | "hi" | "gu" | null;
    multilingual: boolean;
    beam_size: number;
    batch_size: number;
    word_timestamps: boolean;
  };
  vad: { threshold: number; min_speech_ms: number; min_silence_ms: number; speech_pad_ms: number };
  vad_enabled: boolean;
  normalize: boolean;
  noise_reduction: boolean;
  diarization: boolean;
}
