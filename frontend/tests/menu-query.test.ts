import { describe, expect, it } from "vitest";

import { formatPrice } from "@/lib/format";
import { menuUrl, readMenuQuery } from "@/lib/menu-query";
import { categorySchema, imageProblem, menuItemSchema } from "@/lib/schemas";

describe("menu filters in the URL", () => {
  it("reads the filters", () => {
    const params = new URLSearchParams(
      "search= tikka &category_id=2&max_price=9.50&vegan=true&sort=price_asc&page=3",
    );
    expect(readMenuQuery(params)).toEqual({
      search: "tikka",
      category_id: 2,
      max_price: "9.50",
      vegan: true,
      sort: "price_asc",
      page: 3,
    });
  });

  it("ignores values that make no sense", () => {
    const params = new URLSearchParams(
      "category_id=-1&min_price=abc&vegan=maybe&sort=cheap&page=0",
    );
    expect(readMenuQuery(params)).toEqual({});
  });

  it("goes back to page one when a filter changes", () => {
    expect(menuUrl({ search: "pizza", page: 3 }, { category_id: 2 })).toBe(
      "/menu?search=pizza&category_id=2",
    );
  });

  it("keeps the filters when only the page changes", () => {
    expect(menuUrl({ search: "pizza" }, { page: 2 })).toBe("/menu?search=pizza&page=2");
    expect(menuUrl({ search: "pizza", page: 2 }, { page: 1 })).toBe("/menu?search=pizza");
  });

  it("removes empty filters", () => {
    expect(menuUrl({ search: "pizza" }, { search: "" })).toBe("/menu");
  });
});

describe("formatPrice", () => {
  it("shows two decimals", () => {
    expect(formatPrice("8.5")).toBe("$8.50");
    expect(formatPrice("1250.00")).toBe("$1,250.00");
  });
});

const item = {
  name: " Dal ",
  description: "",
  price: "5.50",
  category_id: "2",
  is_available: true,
  is_active: true,
  is_vegetarian: "yes",
  is_vegan: "",
  is_gluten_free: "no",
  spice_level: "",
  ingredients: "lentils",
  allergens: "",
  dietary_info_verified: false,
  preparation_time_minutes: "15",
};
const problems = (change: object) =>
  menuItemSchema.safeParse({ ...item, ...change }).error?.issues.map(({ path }) => path[0]);

describe("menuItemSchema", () => {
  it("turns the form text into what the backend expects", () => {
    expect(menuItemSchema.parse(item)).toEqual({
      ...item,
      name: "Dal",
      description: null,
      category_id: 2,
      is_vegetarian: true,
      is_vegan: null,
      is_gluten_free: false,
      spice_level: null,
      allergens: null,
      preparation_time_minutes: 15,
    });
  });

  it.each(["", "0", "-1", "8.505", "10000", "abc"])("rejects the price %j", (price) => {
    expect(problems({ price })).toContain("price");
  });

  it.each(["0", "181", "1.5"])("rejects %j preparation minutes", (minutes) => {
    expect(problems({ preparation_time_minutes: minutes })).toEqual(["preparation_time_minutes"]);
  });

  it("needs an answer for vegetarian before the details are verified", () => {
    expect(problems({ dietary_info_verified: true, is_vegetarian: "" })).toEqual(["is_vegetarian"]);
  });
});

describe("categorySchema", () => {
  it.each(["", "-1", "1000", "1.5"])("rejects the position %j", (display_order) => {
    const result = categorySchema.safeParse({ name: "Soups", description: "", display_order });
    expect(result.success).toBe(false);
  });
});

describe("imageProblem", () => {
  it("accepts small photos only", () => {
    expect(imageProblem({ type: "image/webp", size: 1000 })).toBeUndefined();
    expect(imageProblem({ type: "image/svg+xml", size: 1000 })).toMatch(/JPEG/);
    expect(imageProblem({ type: "image/png", size: 2 * 1024 * 1024 + 1 })).toMatch(/2 MB/);
  });
});
