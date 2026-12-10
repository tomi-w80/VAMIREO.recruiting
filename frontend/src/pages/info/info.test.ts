import { describe, expect, it } from "vitest";
import { APP_VERSION, projectStatus, releases } from "./docs";
import { headings, slug } from "./Markdown";

describe("Software-Info", () => {
  it("liest Version, Projektstatus und Changelog aus dem Repository", () => {
    expect(APP_VERSION).toMatch(/^\d+\.\d+\.\d+$/);
    expect(projectStatus()).toContain("nicht produktionsbereit");
    const list = releases();
    expect(list[0]?.version).toBe(APP_VERSION);
    expect(list.some((r) => r.version === "0.1.0")).toBe(true);
    expect(list.every((r) => r.body.length > 0)).toBe(true);
  });
});

describe("Handbuch", () => {
  it("erzeugt stabile Anker und ein Inhaltsverzeichnis", () => {
    expect(slug("4.2 Bewerbungsliste")).toBe("4-2-bewerbungsliste");
    expect(slug("Übersicht für Fachbereiche")).toBe("uebersicht-fuer-fachbereiche");
    const toc = headings("# Titel\n## 1. Start\n```\n## kein Titel\n```\n### 1.1 `Code` und *mehr*\n");
    expect(toc).toEqual([
      { level: 2, text: "1. Start", id: "1-start" },
      { level: 3, text: "1.1 Code und mehr", id: "1-1-code-und-mehr" },
    ]);
  });
});
