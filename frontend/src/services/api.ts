import { useAuth } from "@/store/auth";
import type { ApiErrorBody, Health, Recording, Token, User } from "@/types/api";

export class ApiError extends Error {
  status: number;
  code: string;
  details: unknown;
  constructor(status: number, body: ApiErrorBody | null) {
    const first = Array.isArray(body?.error.details) ? (body.error.details[0] as { msg?: string })?.msg : undefined;
    super([body?.error.message ?? `Request failed (${status})`, first].filter(Boolean).join(": "));
    this.status = status;
    this.code = body?.error.code ?? `http_${status}`;
    this.details = body?.error.details;
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = useAuth.getState().token;
  const headers = new Headers(init.headers);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  if (init.body && !(init.body instanceof FormData)) headers.set("Content-Type", "application/json");
  const res = await fetch(path, { ...init, headers });
  if (res.status === 401 && token) useAuth.getState().logout();
  if (!res.ok) throw new ApiError(res.status, await res.json().catch(() => null));
  return res.status === 204 ? (undefined as T) : res.json();
}

export const api = {
  health: () => request<Health>("/api/health"),
  register: (email: string, password: string) =>
    request<User>("/api/auth/register", { method: "POST", body: JSON.stringify({ email, password }) }),
  login: (email: string, password: string) =>
    request<Token>("/api/auth/login", { method: "POST", body: JSON.stringify({ email, password }) }),
  me: () => request<User>("/api/auth/me"),
  listRecordings: () => request<Recording[]>("/api/recordings"),
  upload: (file: File, consent: boolean) => {
    const fd = new FormData();
    fd.append("file", file);
    fd.append("consent", String(consent));
    return request<Recording>("/api/audio/upload", { method: "POST", body: fd });
  },
  deleteRecording: (id: string) => request<void>(`/api/recordings/${id}`, { method: "DELETE" }),
};
