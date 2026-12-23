// @vitest-environment jsdom
import { AxiosError, type AxiosResponse, type InternalAxiosRequestConfig } from "axios";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { api, SESSION_EXPIRED_EVENT } from "@/lib/api";
import { clearToken, getToken, setToken } from "@/lib/auth-token";
import { safeNextPath } from "@/lib/next-path";
import { toAuthError } from "@/services/auth";

const failure = (data: unknown) =>
  new AxiosError("failed", undefined, undefined, undefined, { data } as AxiosResponse);

const reply = (config: InternalAxiosRequestConfig, status: number, data: unknown) => {
  const response = { config, status, data, headers: {}, statusText: "" };
  return status < 400
    ? Promise.resolve(response)
    : Promise.reject(new AxiosError("failed", undefined, config, undefined, response));
};
const unauthorized = { error: { code: "unauthorized", message: "Sign in." } };

describe("expired access token", () => {
  beforeEach(clearToken);

  it("refreshes once and repeats the requests", async () => {
    let refreshes = 0;
    api.defaults.adapter = (config) => {
      if (config.url?.endsWith("/refresh")) {
        refreshes += 1;
        return reply(config, 200, { access_token: "new", user: {} });
      }
      const fresh = config.headers.get("Authorization") === "Bearer new";
      return reply(config, fresh ? 200 : 401, fresh ? "ok" : unauthorized);
    };
    setToken("old");

    const answers = await Promise.all([api.get("/a"), api.get("/b")]);

    expect(answers.map((answer) => answer.data)).toEqual(["ok", "ok"]);
    expect(refreshes).toBe(1);
  });

  it("signs out when the refresh fails", async () => {
    api.defaults.adapter = (config) => reply(config, 401, unauthorized);
    const expired = vi.fn();
    window.addEventListener(SESSION_EXPIRED_EVENT, expired);
    setToken("old");

    await expect(api.get("/a")).rejects.toThrow();

    expect(expired).toHaveBeenCalledOnce();
    expect(getToken()).toBeNull();
    window.removeEventListener(SESSION_EXPIRED_EVENT, expired);
  });
});

describe("safeNextPath", () => {
  it("keeps a path on this site", () => {
    expect(safeNextPath("/admin")).toBe("/admin");
  });

  it.each([null, "https://evil.example", "//evil.example", "/\\evil.example"])(
    "rejects %j",
    (next) => {
      expect(safeNextPath(next)).toBe("/profile");
    },
  );
});

describe("toAuthError", () => {
  it("maps server fields to form fields", () => {
    const error = toAuthError(
      failure({
        error: {
          code: "validation_error",
          message: "The request is invalid.",
          details: [{ field: "full_name", message: "Too short." }],
        },
      }),
    );
    expect(error.fieldErrors).toEqual({ name: "Too short." });
  });

  it("marks a used email", () => {
    const error = toAuthError(
      failure({ error: { code: "email_already_registered", message: "Already registered." } }),
    );
    expect(error.fieldErrors.email).toBe("Already in use.");
  });

  it("explains when the server is unreachable", () => {
    expect(toAuthError(new Error("offline")).message).toContain("could not be reached");
  });
});
