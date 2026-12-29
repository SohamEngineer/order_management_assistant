import { AxiosError, type AxiosResponse } from "axios";
import { describe, expect, it, vi } from "vitest";

import { api } from "@/lib/api";
import type { MenuItemInput } from "@/lib/schemas";
import { createItem, saveCategory } from "@/services/admin-menu";
import { getMenuItem, listMenu } from "@/services/menu";

import { soup, starters } from "./menu-fixtures";

const answer = (data: unknown) => ({ data }) as AxiosResponse;
const failure = (status: number) =>
  new AxiosError("failed", undefined, undefined, undefined, {
    status,
    data: { error: { code: "x", message: "It failed." } },
  } as AxiosResponse);

describe("menu requests", () => {
  it("does not ask the server when the price range is the wrong way round", async () => {
    const get = vi.spyOn(api, "get");
    await expect(listMenu({ min_price: "9", max_price: "5" })).rejects.toThrow(/lowest price/);
    expect(get).not.toHaveBeenCalled();
  });

  it("returns null for a dish that does not exist", async () => {
    const get = vi.spyOn(api, "get").mockRejectedValue(failure(404));
    await expect(getMenuItem("99")).resolves.toBeNull();
    await expect(getMenuItem("../admin")).resolves.toBeNull();
    expect(get).toHaveBeenCalledTimes(1);
  });

  it("reports other failures", async () => {
    vi.spyOn(api, "get").mockRejectedValue(failure(500));
    await expect(getMenuItem("1")).rejects.toThrow("It failed.");
  });

  it("returns the dish", async () => {
    vi.spyOn(api, "get").mockResolvedValue(answer(soup));
    await expect(getMenuItem("1")).resolves.toEqual(soup);
  });
});

describe("menu management", () => {
  it("does not send the fields that a new item cannot have", async () => {
    const post = vi.spyOn(api, "post").mockResolvedValue(answer(soup));
    const input = { name: "Dal", price: "5.00", category_id: 2 } as MenuItemInput;
    await createItem({ ...input, is_active: true });
    expect(post).toHaveBeenCalledWith("/api/v1/admin/menu", input);
  });

  it("keeps the fields that the form does not show", async () => {
    const put = vi.spyOn(api, "put").mockResolvedValue(answer({}));
    const input = { name: "Small plates", description: null, display_order: 3 };
    await saveCategory(input, { ...starters, is_active: false });
    expect(put).toHaveBeenCalledWith("/api/v1/admin/categories/1", {
      ...input,
      image_url: starters.image_url,
      is_active: false,
    });
  });
});
