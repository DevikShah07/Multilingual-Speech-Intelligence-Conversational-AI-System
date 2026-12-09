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
