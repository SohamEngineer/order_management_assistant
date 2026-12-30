// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { MenuBrowser } from "@/components/menu/menu-browser";
import { MenuItemDetails } from "@/components/menu/menu-item-details";
import { AuthError } from "@/services/auth";
import * as menu from "@/services/menu";

import { soup, starters, verifiedSoup } from "./menu-fixtures";

const router = vi.hoisted(() => ({ push: vi.fn(), replace: vi.fn() }));
vi.mock("next/navigation", () => ({
  useRouter: () => router,
  useSearchParams: () => new URLSearchParams(window.location.search),
}));
vi.mock("@/services/menu", async (importOriginal) => ({
  ...(await importOriginal<typeof menu>()),
  listMenu: vi.fn(),
  listCategories: vi.fn(),
  getMenuItem: vi.fn(),
}));

const page = (items: menu.MenuItem[], total = items.length, total_pages = 1): menu.MenuPage => ({
  items,
  page: 1,
  page_size: 12,
  total,
  total_pages,
});

beforeEach(() => {
  router.push.mockReset();
  router.replace.mockReset();
  window.history.replaceState(null, "", "/menu");
  vi.mocked(menu.listMenu)
    .mockReset()
    .mockResolvedValue(page([soup]));
  vi.mocked(menu.listCategories).mockReset().mockResolvedValue([starters]);
});
afterEach(cleanup);

describe("MenuBrowser", () => {
  it("asks for the filters in the address and links to each dish", async () => {
    window.history.replaceState(null, "", "/menu?search=soup&sort=price_asc");
    render(<MenuBrowser />);

    const link = await screen.findByRole("link", { name: /Tomato Soup/ });
    expect(link.getAttribute("href")).toBe("/menu/1");
    expect(screen.getByText("$4.50")).toBeDefined();
    expect(screen.getByRole("status").textContent).toBe("1 dish");
    expect(menu.listMenu).toHaveBeenCalledWith({ search: "soup", sort: "price_asc" });
  });

  it("puts the search in the address after the typing stops", async () => {
    render(<MenuBrowser />);
    const input = screen.getByLabelText("Search the menu");
    fireEvent.focus(input);
    fireEvent.change(input, { target: { value: "to" } });
    fireEvent.change(input, { target: { value: "tomato " } });

    await waitFor(() =>
      expect(router.replace).toHaveBeenCalledWith("/menu?search=tomato", { scroll: false }),
    );
    expect(router.replace).toHaveBeenCalledTimes(1);
  });

  it("filters by category", async () => {
    render(<MenuBrowser />);
    fireEvent.click(await screen.findByRole("button", { name: "Starters" }));
    expect(router.push).toHaveBeenCalledWith("/menu?category_id=1", { scroll: false });
  });

  it("offers to clear the filters when nothing matches", async () => {
    vi.mocked(menu.listMenu).mockResolvedValue(page([]));
    render(<MenuBrowser />);
    const link = await screen.findByRole("link", { name: "Clear filters" });
    expect(link.getAttribute("href")).toBe("/menu");
  });

  it("links to the next page with the same filters", async () => {
    window.history.replaceState(null, "", "/menu?category_id=1");
    vi.mocked(menu.listMenu).mockResolvedValue(page([soup], 20, 2));
    render(<MenuBrowser />);
    const next = await screen.findByRole("link", { name: "Next" });
    expect(next.getAttribute("href")).toBe("/menu?category_id=1&page=2");
    expect(screen.queryByRole("link", { name: "Previous" })).toBeNull();
  });

  it("shows an error and tries again", async () => {
    vi.mocked(menu.listMenu).mockRejectedValueOnce(new AuthError("The server is away."));
    vi.mocked(menu.listCategories).mockRejectedValueOnce(new AuthError("The server is away."));
    render(<MenuBrowser />);
    expect(await screen.findByText("The server is away.")).toBeDefined();

    fireEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByRole("link", { name: /Tomato Soup/ })).toBeDefined();
    expect(await screen.findByRole("button", { name: "Starters" })).toBeDefined();
  });
});

describe("MenuItemDetails", () => {
  it("shows verified dietary details", async () => {
    vi.mocked(menu.getMenuItem).mockResolvedValue(verifiedSoup);
    render(<MenuItemDetails id="1" />);

    expect(await screen.findByRole("heading", { name: "Tomato Soup" })).toBeDefined();
    expect(screen.getByText("Vegetarian")).toBeDefined();
    expect(screen.queryByText("Vegan")).toBeNull();
    expect(screen.getByText("milk")).toBeDefined();
    expect(screen.getByText(/If you have a food allergy/)).toBeDefined();
  });

  it("never presents unverified details as facts", async () => {
    vi.mocked(menu.getMenuItem).mockResolvedValue({
      ...verifiedSoup,
      dietary_info_verified: false,
    });
    render(<MenuItemDetails id="1" />);

    expect(await screen.findByText(/has not been verified/)).toBeDefined();
    expect(screen.queryByText("Vegetarian")).toBeNull();
    expect(screen.queryByText("milk")).toBeNull();
  });

  it("explains when the dish does not exist", async () => {
    vi.mocked(menu.getMenuItem).mockResolvedValue(null);
    render(<MenuItemDetails id="999" />);
    expect(await screen.findByText("This dish is not on the menu")).toBeDefined();
  });
});
