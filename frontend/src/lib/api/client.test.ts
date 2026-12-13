import { beforeEach, describe, expect, it, vi } from "vitest";
import { requestData, setUnauthorizedHandler } from "./client";
import { ApiError } from "./errors";
import {
  clearAccessToken,
  readAccessToken,
  storeAccessToken,
} from "../auth/session-storage";

describe("generated API response boundary", () => {
  beforeEach(() => {
    clearAccessToken();
    setUnauthorizedHandler(undefined);
  });

  it("expires an authenticated session on a protected 401", async () => {
    const expired = vi.fn();
    storeAccessToken("test-session-token");
    setUnauthorizedHandler(expired);

    await expect(
      requestData(
        Promise.resolve({
          error: {
            error: { code: "AUTHENTICATION_FAILED", message: "Invalid token" },
          },
          response: new Response(null, { status: 401 }),
        }),
      ),
    ).rejects.toMatchObject({ status: 401, code: "AUTHENTICATION_FAILED" });

    expect(readAccessToken()).toBeNull();
    expect(expired).toHaveBeenCalledOnce();
  });

  it("does not expire a session after an invalid login response", async () => {
    const expired = vi.fn();
    storeAccessToken("existing-session-token");
    setUnauthorizedHandler(expired);

    await expect(
      requestData(
        Promise.resolve({
          error: {
            error: {
              code: "AUTHENTICATION_FAILED",
              message: "Invalid credentials",
            },
          },
          response: new Response(null, { status: 401 }),
        }),
        { authenticated: false },
      ),
    ).rejects.toBeInstanceOf(ApiError);

    expect(readAccessToken()).toBe("existing-session-token");
    expect(expired).not.toHaveBeenCalled();
  });

  it("allows an empty response only for an explicitly allowed 204", async () => {
    await expect(
      requestData<void>(
        Promise.resolve({
          data: undefined,
          response: new Response(null, { status: 204 }),
        }),
        { allowEmpty: true },
      ),
    ).resolves.toBeUndefined();

    await expect(
      requestData<void>(
        Promise.resolve({
          data: undefined,
          response: new Response(null, { status: 200 }),
        }),
        { allowEmpty: true },
      ),
    ).rejects.toMatchObject({ status: 200, code: "EMPTY_RESPONSE" });
  });
});
