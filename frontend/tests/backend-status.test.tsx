// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { BackendStatus } from "@/components/backend-status";
import * as health from "@/services/health";

vi.mock("@/services/health", async (importOriginal) => ({
  ...(await importOriginal<typeof health>()),
  getBackendHealth: vi.fn(),
}));

beforeEach(() => vi.mocked(health.getBackendHealth).mockReset());
afterEach(cleanup);

describe("BackendStatus", () => {
  it("shows OK when the backend is ready", async () => {
    vi.mocked(health.getBackendHealth).mockResolvedValue("ok");
    render(<BackendStatus />);

    expect(screen.getByText("Checking the backend…")).toBeDefined();
    expect(await screen.findByText("Backend: OK")).toBeDefined();
    expect(screen.queryByRole("button", { name: "Check again" })).toBeNull();
  });

  it("offers a retry when the backend cannot be reached", async () => {
    vi.mocked(health.getBackendHealth)
      .mockResolvedValueOnce("unreachable")
      .mockResolvedValueOnce("ok");
    render(<BackendStatus />);

    expect(await screen.findByText("Cannot reach the backend")).toBeDefined();
    fireEvent.click(screen.getByRole("button", { name: "Check again" }));

    expect(await screen.findByText("Backend: OK")).toBeDefined();
    expect(health.getBackendHealth).toHaveBeenCalledTimes(2);
  });

  it("explains a database problem", async () => {
    vi.mocked(health.getBackendHealth).mockResolvedValue("database_unavailable");
    render(<BackendStatus />);

    expect(await screen.findByText("Backend is running, database is not")).toBeDefined();
  });
});
