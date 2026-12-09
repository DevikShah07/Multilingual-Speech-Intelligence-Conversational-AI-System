import { afterEach, describe, expect, it, vi } from "vitest";
import { api, ApiError } from "@/services/api";
import { useAuth } from "@/store/auth";

afterEach(() => {
  vi.restoreAllMocks();
  useAuth.getState().logout();
});

const respond = (status: number, body: unknown) =>
  vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(JSON.stringify(body), { status }));

describe("api client", () => {
  it("sends the bearer token", async () => {
    useAuth.getState().login("tok", "a@b.c");
    const f = respond(200, []);
    await api.listRecordings();
    expect(new Headers(f.mock.calls[0][1]!.headers).get("Authorization")).toBe("Bearer tok");
  });

  it("maps the backend error shape to ApiError", async () => {
    respond(415, { error: { code: "unsupported_format", message: "bad type", details: null } });
    const err = await api.listRecordings().catch((e) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err.code).toBe("unsupported_format");
    expect(err.message).toBe("bad type");
  });

  it("logs out on 401 with a stale token", async () => {
    useAuth.getState().login("old", "a@b.c");
    respond(401, { error: { code: "unauthorized", message: "x", details: null } });
    await api.me().catch(() => {});
    expect(useAuth.getState().token).toBeNull();
  });
});
