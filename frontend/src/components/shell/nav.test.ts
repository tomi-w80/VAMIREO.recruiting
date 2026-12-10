import { describe, expect, it } from "vitest";
import { isActive } from "./nav";

describe("isActive", () => {
  const list = { to: "/bewerbungen", label: "Alle", match: (p: string) => p.startsWith("/bewerbungen/") };
  const board = { to: "/bewerbungen?view=tafel", label: "Tafel" };
  it("unterscheidet Liste und Tafel", () => {
    expect(isActive(list, "/bewerbungen")).toBe(true);
    expect(isActive(list, "/bewerbungen?status=in_pruefung")).toBe(true);
    expect(isActive(board, "/bewerbungen")).toBe(false);
    expect(isActive(board, "/bewerbungen?view=tafel")).toBe(true);
    expect(isActive(list, "/bewerbungen?view=tafel")).toBe(false);
  });
  it("berücksichtigt Detailseiten", () => {
    expect(isActive(list, "/bewerbungen/abc")).toBe(true);
  });
});
