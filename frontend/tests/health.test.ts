import { AxiosError, type AxiosResponse } from "axios";
import { describe, expect, it, vi } from "vitest";

import { api } from "@/lib/api";
import { getBackendHealth } from "@/services/health";

describe("getBackendHealth", () => {
  it("reports ok when the readiness check passes", async () => {
    vi.spyOn(api, "get").mockResolvedValue({ data: { status: "ok" } } as AxiosResponse);

    await expect(getBackendHealth()).resolves.toBe("ok");
    expect(api.get).toHaveBeenCalledWith("/health/ready", { signal: undefined });
  });

  it("reports a database problem when the backend answers 503", async () => {
    const response = { status: 503 } as AxiosResponse;
    vi.spyOn(api, "get").mockRejectedValue(
      new AxiosError("Service Unavailable", "ERR_BAD_RESPONSE", undefined, undefined, response),
    );

    await expect(getBackendHealth()).resolves.toBe("database_unavailable");
  });

  it("reports unreachable when nothing answers", async () => {
    vi.spyOn(api, "get").mockRejectedValue(new AxiosError("Network Error", "ERR_NETWORK"));

    await expect(getBackendHealth()).resolves.toBe("unreachable");
  });
});
