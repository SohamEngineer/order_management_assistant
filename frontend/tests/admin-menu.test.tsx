// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { CategoryManager } from "@/components/admin/category-manager";
import { MenuItemForm } from "@/components/admin/menu-item-form";
import { MenuManager } from "@/components/admin/menu-manager";
import * as admin from "@/services/admin-menu";
import { AuthError } from "@/services/auth";

import { soup, starters, verifiedSoup } from "./menu-fixtures";

vi.mock("@/services/admin-menu", () => ({
  listAdminItems: vi.fn(),
  listAdminCategories: vi.fn(),
  createItem: vi.fn(),
  updateItem: vi.fn(),
  uploadItemImage: vi.fn(),
  deactivateItem: vi.fn(),
  setAvailability: vi.fn(),
  saveCategory: vi.fn(),
  setCategoryActive: vi.fn(),
  deleteCategory: vi.fn(),
}));

const type = (label: string, value: string) =>
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
const click = (name: string) => fireEvent.click(screen.getByRole("button", { name }));
const photo = new File(["photo"], "soup.png", { type: "image/png" });

beforeEach(() => {
  for (const request of Object.values(admin)) vi.mocked(request).mockReset();
  vi.mocked(admin.listAdminItems).mockResolvedValue([soup]);
  vi.mocked(admin.listAdminCategories).mockResolvedValue([starters]);
  vi.mocked(admin.createItem).mockResolvedValue(soup);
  vi.mocked(admin.updateItem).mockResolvedValue(soup);
  vi.mocked(admin.uploadItemImage).mockResolvedValue("https://images.example.com/1.png");
});
afterEach(cleanup);

describe("MenuItemForm", () => {
  const onSaved = vi.fn();
  const show = (item: admin.AdminMenuItem | null) =>
    render(
      <MenuItemForm item={item} categories={[starters]} onSaved={onSaved} onCancel={vi.fn()} />,
    );
  beforeEach(() => onSaved.mockReset());

  it("does not send an incomplete item", () => {
    show(null);
    click("Save item");
    expect(screen.getByText("Enter a name with at least 2 characters.")).toBeDefined();
    expect(screen.getByText("Choose a category.")).toBeDefined();
    expect(admin.createItem).not.toHaveBeenCalled();
  });

  it("creates the item, then uploads its photo", async () => {
    show(null);
    type("Name", "Tomato Soup");
    type("Price", "4.50");
    type("Category", "1");
    fireEvent.change(screen.getByLabelText("Photo"), { target: { files: [photo] } });
    click("Save item");

    await waitFor(() => expect(onSaved).toHaveBeenCalledWith("Tomato Soup"));
    expect(admin.createItem).toHaveBeenCalledWith(
      expect.objectContaining({ name: "Tomato Soup", price: "4.50", category_id: 1 }),
    );
    expect(admin.uploadItemImage).toHaveBeenCalledWith(1, photo);
  });

  it("does not create the item twice when only the photo failed", async () => {
    vi.mocked(admin.uploadItemImage).mockRejectedValueOnce(new AuthError("Storage is off."));
    show(null);
    type("Name", "Tomato Soup");
    type("Price", "4.50");
    type("Category", "1");
    fireEvent.change(screen.getByLabelText("Photo"), { target: { files: [photo] } });
    click("Save item");
    expect(
      await screen.findByText("The item was saved, but the photo was not. Storage is off."),
    ).toBeDefined();
    expect(onSaved).not.toHaveBeenCalled();

    click("Save item");
    await waitFor(() => expect(onSaved).toHaveBeenCalled());
    expect(admin.createItem).toHaveBeenCalledTimes(1);
    expect(admin.updateItem).toHaveBeenCalledTimes(1);
  });

  it("refuses a file that is not a photo", () => {
    show(soup);
    const file = new File(["x"], "menu.pdf", { type: "application/pdf" });
    fireEvent.change(screen.getByLabelText("Photo"), { target: { files: [file] } });
    expect(screen.getByText("Choose a JPEG, PNG or WebP image.")).toBeDefined();
  });

  it("asks to verify again after the allergens change", async () => {
    show(verifiedSoup);
    const verified = screen.getByLabelText<HTMLInputElement>(
      "I have verified these dietary details",
    );
    expect(verified.checked).toBe(true);

    type("Allergens (optional)", "milk, celery");
    expect(verified.checked).toBe(false);

    click("Save item");
    await waitFor(() =>
      expect(admin.updateItem).toHaveBeenCalledWith(
        1,
        expect.objectContaining({ allergens: "milk, celery", dietary_info_verified: false }),
      ),
    );
  });
});

describe("MenuManager", () => {
  it("changes the availability and loads the list again", async () => {
    render(<MenuManager />);
    fireEvent.click(await screen.findByRole("switch", { name: "Tomato Soup is available" }));

    await waitFor(() => expect(admin.setAvailability).toHaveBeenCalledWith(1, false));
    await waitFor(() => expect(admin.listAdminItems).toHaveBeenCalledTimes(2));
  });

  it("hides an item only after a confirmation", async () => {
    render(<MenuManager />);
    fireEvent.click(await screen.findByRole("button", { name: "Hide Tomato Soup" }));
    expect(admin.deactivateItem).not.toHaveBeenCalled();

    const question = screen.getByRole("group", { name: "Hide it from customers?" });
    fireEvent.click(within(question).getByRole("button", { name: "Hide" }));
    await waitFor(() => expect(admin.deactivateItem).toHaveBeenCalledWith(1));
  });

  it("finds hidden items", async () => {
    const old = { ...soup, id: 2, name: "Old Soup", is_active: false };
    vi.mocked(admin.listAdminItems).mockResolvedValue([soup, old]);
    render(<MenuManager />);
    await screen.findByText("Tomato Soup");

    type("Show", "hidden");
    expect(screen.queryByText("Tomato Soup")).toBeNull();
    expect(screen.getByText("Old Soup")).toBeDefined();
  });
});

describe("CategoryManager", () => {
  it("shows why a category cannot be deleted", async () => {
    vi.mocked(admin.deleteCategory).mockRejectedValue(new AuthError("It still has menu items."));
    render(<CategoryManager />);
    fireEvent.click(await screen.findByRole("button", { name: "Delete Starters" }));
    click("Delete");
    expect(await screen.findByText("It still has menu items.")).toBeDefined();
  });

  it("edits a category", async () => {
    render(<CategoryManager />);
    fireEvent.click(await screen.findByRole("button", { name: "Edit Starters" }));
    type("Name", "Small plates");
    click("Save category");

    expect(await screen.findByText("Small plates was saved.")).toBeDefined();
    expect(admin.saveCategory).toHaveBeenCalledWith(
      { name: "Small plates", description: null, display_order: 0 },
      starters,
    );
  });
});
