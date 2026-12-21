import { existsSync, readFileSync } from "node:fs";
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

// Version 0.5.7: Karriereportal wie die Website der Gesellschaft – Verweise im Band, linke
// Seitennavigation mit Bild, Fußzeile mit Symbolen, Suche im Band, Einleitung über die volle Breite,
// Anschrift im Kopf abschaltbar. Läuft als letzter Test gegen denselben Stack. Alle Adressen und Daten
// sind fiktiv (example.org).

const ADMIN = process.env.E2E_ADMIN_USER ?? "admin";
const ADMIN_PW = process.env.E2E_ADMIN_PASSWORD ?? "";
const BASE = process.env.E2E_BASE_URL ?? "http://127.0.0.1:8480";
const ORIGIN = new URL(BASE).origin;
const STATE_FILE = new URL("../.state/admin.json", import.meta.url);
const JOB_TITLE = "Heilerziehungspfleger (m/w/d) – E2E-Teststelle";
const SITE = "https://www.example.org";
// 2×2 Pixel, gültiges PNG
const PNG = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAAFklEQVR4nGNgYPj/n4GBgYGBgYEBAAQKAf8vqk4bAAAAAElFTkSuQmCC",
  "base64",
);

test.describe.configure({ mode: "serial" });

function watchProblems(page: Page) {
  const problems: string[] = [];
  page.on("console", (m) => {
    if (m.type() === "error" && !m.text().startsWith("Failed to load resource"))
      problems.push(m.text());
  });
  page.on("request", (r) => {
    const url = new URL(r.url());
    if (url.protocol.startsWith("http") && url.origin !== ORIGIN)
      problems.push(`Externe Anfrage: ${r.url()}`);
  });
  return problems;
}

async function adminLogin(page: Page) {
  if (!existsSync(STATE_FILE))
    throw new Error("phase1.spec.ts muss vorher laufen.");
  const state = JSON.parse(readFileSync(STATE_FILE, "utf8")) as {
    recovery: string[];
  };
  await page.goto("/app/");
  await page.getByRole("button", { name: "Lokales Konto" }).click();
  await page.getByLabel("Benutzername").fill(ADMIN);
  // Anmeldebremse von nginx (10/min je IP): bei 429 kurz warten und erneut anmelden
  for (let attempt = 0; attempt < 8; attempt++) {
    await page.getByLabel("Passwort", { exact: true }).fill(ADMIN_PW);
    const response = page.waitForResponse((r) =>
      r.url().endsWith("/auth/login"),
    );
    await page.getByRole("button", { name: "Anmelden" }).click();
    if ((await response).status() !== 429) break;
    await page.waitForTimeout(8_000);
  }
  await page.getByLabel("Code").fill(state.recovery[6]!);
  await page.getByRole("button", { name: "Bestätigen" }).click();
  await expect(page.getByRole("heading", { name: /Willkommen/ })).toBeVisible();
}

async function axe(page: Page, label: string) {
  const result = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
    .analyze();
  const issues = result.violations.map(
    (v) =>
      `${label}: ${v.id} ${v.help} – ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`,
  );
  expect(issues).toEqual([]);
}

test("sys → Einstellungen: Verweise der Website eintragen, ungültige Zeile wird gemeldet", async ({
  page,
}) => {
  const problems = watchProblems(page);
  await adminLogin(page);
  await page.goto("/app/admin/einstellungen");
  await expect(
    page.getByRole("heading", { name: "Einstellungen", level: 1 }),
  ).toBeVisible();

  await page
    .getByLabel("Name, Anschrift und Kontakt der Gesellschaft im Kopf")
    .uncheck();
  await page
    .getByLabel("Verweis „Startseite“ im Band (Adresse Ihrer Website)")
    .fill(`${SITE}/startseite.html`);
  const band = page.getByLabel("Verweise im Band (rechts, vor der Suche)");
  // Formatfehler wird vor dem Speichern mit Zeilennummer gemeldet
  await band.fill(`Aktuelles | ${SITE}/aktuelles.html\nVeranstaltungen`);
  await page.getByRole("button", { name: "Speichern" }).click();
  await expect(
    page.getByText(/Zeile 2: Bitte im Format „Bezeichnung \| Adresse“/),
  ).toBeVisible();
  // Unzulässige Adresse wird vom Server abgelehnt
  await band.fill(
    `Aktuelles | ${SITE}/aktuelles.html\nVeranstaltungen | javascript:alert(1)`,
  );
  await page.getByRole("button", { name: "Speichern" }).click();
  await expect(page.getByText(/Eintrag 2: Adresse im Format/)).toBeVisible();
  await axe(page, "Einstellungen mit Fehler in den Verweisen");

  await band.fill(
    [
      `Aktuelles | ${SITE}/aktuelles.html`,
      `Veranstaltungen | ${SITE}/veranstaltungen.html`,
      `Dienstleistungen | ${SITE}/dienstleistungen.html`,
    ].join("\n"),
  );
  await page
    .getByLabel("Überschrift der Seitennavigation")
    .fill("Das sind wir");
  await page
    .getByLabel("Verweise der Seitennavigation (links)")
    .fill(
      [
        `Unser Verein | ${SITE}/unser-verein.html`,
        `Historie | ${SITE}/historie.html`,
        `Unsere Stellenangebote | ${ORIGIN}/karriere/`,
        `Spenden & Ehrenamt | ${SITE}/spenden.html`,
      ].join("\n"),
    );
  await page
    .getByLabel("Hervorgehobene Kästen unter der Seitennavigation")
    .fill(`Ansprechpartner | ${SITE}/ansprechpartner.html`);
  await page
    .getByLabel("Verweise in der Fußzeile")
    .fill(
      [
        `Bedienungshilfen | ${SITE}/bedienungshilfen.html | frage`,
        `Kontakt | ${SITE}/kontakt.html | telefon`,
        `Anfahrt | ${SITE}/anfahrt.html | auto`,
      ].join("\n"),
    );
  await page.getByRole("button", { name: "Speichern" }).click();
  await expect(
    page.getByText("Gespeichert. Die Einstellungen gelten ab sofort."),
  ).toBeVisible();
  await expect(page.getByLabel("Verweise in der Fußzeile")).toHaveValue(
    /Kontakt \| https:\/\/www\.example\.org\/kontakt\.html \| telefon/,
  );
  await axe(page, "Einstellungen mit Verweisen der Website");

  await page.goto("/app/admin/organisation");
  await page.locator("#portal-side-image-file").setInputFiles({
    name: "symbol.png",
    mimeType: "image/png",
    buffer: PNG,
  });
  await expect(
    page.getByText("Das Bild der Seitennavigation wurde gespeichert."),
  ).toBeVisible();
  await axe(page, "Organisation mit Bild der Seitennavigation");
  expect(problems).toEqual([]);
});

for (const scheme of ["light", "dark"] as const) {
  test(`Karriereportal wie die Website: Band, Seitennavigation, Suche und Fußzeile (${scheme === "light" ? "hell" : "dunkel"})`, async ({
    browser,
  }) => {
    const ctx = await browser.newContext({
      viewport: { width: 1280, height: 900 },
      colorScheme: scheme,
    });
    const page = await ctx.newPage();
    const problems = watchProblems(page);
    await page.goto("/karriere/");
    await expect(
      page.getByRole("heading", { name: "Unsere Stellenangebote", level: 1 }),
    ).toBeVisible();

    // Kopf nur mit Logo (Anschrift abgeschaltet), Band mit Startseite und Verweisen
    const header = page.getByRole("banner");
    await expect(header.locator("address")).toHaveCount(0);
    const band = page.getByRole("navigation", { name: "Hauptnavigation" });
    await expect(
      band.getByRole("link", { name: "Startseite" }),
    ).toHaveAttribute("href", `${SITE}/startseite.html`);
    await expect(
      band.getByRole("link", { name: "Veranstaltungen" }),
    ).toHaveAttribute("href", `${SITE}/veranstaltungen.html`);

    // Seitennavigation: Verweis auf das Portal selbst ist die aktuelle Seite
    const side = page.getByRole("navigation", { name: "Das sind wir" });
    await expect(
      side.getByRole("link", { name: "Unsere Stellenangebote" }),
    ).toHaveAttribute("aria-current", "page");
    await expect(side.getByRole("link", { name: "Historie" })).toHaveAttribute(
      "href",
      `${SITE}/historie.html`,
    );
    await expect(
      side.getByRole("link", { name: "Ansprechpartner" }),
    ).toBeVisible();
    const image = side.locator("img.portal-side-image");
    await expect(image).toHaveAttribute("alt", "");
    expect(
      await image.evaluate((img: HTMLImageElement) => img.naturalWidth),
    ).toBe(2);

    // Einleitung nutzt die ganze Breite des Inhalts (vorher nur etwa die Hälfte)
    const main = page.locator("#inhalt");
    const h1 = main.getByRole("heading", { level: 1 });
    const [mainBox, h1Box] = [await main.boundingBox(), await h1.boundingBox()];
    expect(mainBox && h1Box).toBeTruthy();
    const intro = main.locator(".portal-intro");
    if (await intro.count()) {
      const introBox = await intro.boundingBox();
      expect(introBox!.width).toBeGreaterThan(mainBox!.width - 110);
    }

    // Schriften lokal: Roboto Condensed ist geladen, ohne Anfrage ins Internet
    expect(
      await page.evaluate(async () => {
        await document.fonts.ready;
        return document.fonts.check('14px "Roboto Condensed"');
      }),
    ).toBe(true);

    // Fußzeile mit eigenen Verweisen, Impressum und Datenschutz des Portals
    const foot = page.getByRole("navigation", { name: "Weitere Verweise" });
    await expect(foot.getByRole("link", { name: "Kontakt" })).toHaveAttribute(
      "href",
      `${SITE}/kontakt.html`,
    );
    await expect(foot.getByRole("link", { name: "Impressum" })).toBeVisible();
    await axe(page, `Portal wie die Website (${scheme})`);

    // Suche im Band filtert sofort und ist über die Adresse teilbar
    const search = band.getByRole("searchbox", { name: "Suche" });
    await search.fill("zzz-keine-stelle");
    await expect(page).toHaveURL(/\?q=zzz-keine-stelle/);
    await expect(page.locator("summary", { hasText: JOB_TITLE })).toHaveCount(
      0,
    );
    await expect(page.getByRole("status")).toContainText(
      "0 Stellen zur Suche „zzz-keine-stelle“",
    );
    await axe(page, `Suche ohne Treffer (${scheme})`);
    await page.getByRole("link", { name: "Suche zurücksetzen" }).click();
    await expect(page.locator("summary", { hasText: JOB_TITLE })).toBeVisible();
    await search.fill("Teststelle");
    await expect(page.locator("summary", { hasText: JOB_TITLE })).toBeVisible();

    // Von einer anderen Seite aus führt die Suche zur gefilterten Übersicht
    await foot.getByRole("link", { name: "Impressum" }).click();
    await expect(page).toHaveURL(/\/karriere\/impressum$/);
    await band.getByRole("searchbox", { name: "Suche" }).fill("E2E");
    await page.keyboard.press("Enter");
    await expect(page).toHaveURL(/\/karriere\/?\?q=E2E$/);
    await expect(page.locator("summary", { hasText: JOB_TITLE })).toBeVisible();
    expect(problems).toEqual([]);
    await ctx.close();
  });
}

test("Karriereportal wie die Website auf dem Smartphone", async ({
  browser,
}) => {
  const ctx = await browser.newContext({
    viewport: { width: 390, height: 844 },
  });
  const page = await ctx.newPage();
  const problems = watchProblems(page);
  await page.goto("/karriere/");
  await expect(
    page.getByRole("heading", { name: "Unsere Stellenangebote", level: 1 }),
  ).toBeVisible();
  // Bild der Seitennavigation entfällt mobil, Verweise bleiben erreichbar
  await expect(page.locator("img.portal-side-image")).toBeHidden();
  await expect(
    page
      .getByRole("navigation", { name: "Das sind wir" })
      .getByRole("link", { name: "Historie" }),
  ).toBeVisible();
  const width = await page.evaluate(() => document.documentElement.scrollWidth);
  expect(width).toBeLessThanOrEqual(390);
  await axe(page, "Portal wie die Website (mobil)");
  expect(problems).toEqual([]);
  await ctx.close();
});
