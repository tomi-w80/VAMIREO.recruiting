import { existsSync, readFileSync } from "node:fs";
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

// Version 0.5.1: Karriereportal im Stil der Website der Gesellschaft – Überschrift, Einleitung,
// Leistenfarbe (sys → Einstellungen) und eigenes Portal-Logo (seit 0.5.5 sys → Organisation), Stellen als aufklappbare Leisten,
// Datenschutz-Leiste, Fußzeile. Läuft nach den übrigen Tests gegen denselben Stack. Alle Daten sind fiktiv.

const ADMIN = process.env.E2E_ADMIN_USER ?? "admin";
const ADMIN_PW = process.env.E2E_ADMIN_PASSWORD ?? "";
const BASE = process.env.E2E_BASE_URL ?? "http://127.0.0.1:8480";
const ORIGIN = new URL(BASE).origin;
const STATE_FILE = new URL("../.state/admin.json", import.meta.url);
const COMPANY = "Musterträger gGmbH (fiktiv)";
const JOB_TITLE = "Heilerziehungspfleger (m/w/d) – E2E-Teststelle";
const INTRO =
  "Wir bedanken uns für Ihr Interesse an einer Tätigkeit in unserem fiktiven Unternehmen.";
// 2×2 Pixel, gültiges PNG (wird im Browser tatsächlich dekodiert)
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
  for (let attempt = 0; attempt < 4; attempt++) {
    await page.getByLabel("Passwort", { exact: true }).fill(ADMIN_PW);
    const response = page.waitForResponse((r) =>
      r.url().endsWith("/auth/login"),
    );
    await page.getByRole("button", { name: "Anmelden" }).click();
    if ((await response).status() !== 429) break;
    await page.waitForTimeout(7_000);
  }
  await page.getByLabel("Code").fill(state.recovery[3]!);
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

test("sys → Einstellungen und Organisation: Überschrift, Einleitung, Leistenfarbe und Portal-Logo", async ({
  page,
}) => {
  const problems = watchProblems(page);
  await adminLogin(page);
  await page.goto("/app/admin/einstellungen");
  await expect(
    page.getByRole("heading", { name: "Einstellungen", level: 1 }),
  ).toBeVisible();
  await expect(page.getByLabel("Überschrift der Stellenübersicht")).toHaveValue(
    "Unsere Stellenangebote",
  );

  const intro = page.getByRole("textbox", {
    name: "Einleitung der Stellenübersicht",
  });
  await intro.click();
  await page.keyboard.type(INTRO);
  await page.keyboard.press("Enter");
  await page.keyboard.type(
    "Wir möchten ausdrücklich Menschen mit Beeinträchtigung motivieren, sich zu bewerben.",
  );

  // Zu helle Leistenfarbe wird mit verständlicher Meldung abgelehnt (Kontrast mit weißer Schrift)
  const color = page.getByLabel("Farbe der Stellenleisten");
  await color.fill("#1f82c0");
  await page.getByRole("button", { name: "Speichern" }).click();
  await expect(
    page.getByText(/nicht ausreichend lesbar/).first(),
  ).toBeVisible();
  await axe(page, "Einstellungen mit Farbfehler");
  await color.fill("#1a73ab");
  await page.getByRole("button", { name: "Speichern" }).click();
  await expect(
    page.getByText("Gespeichert. Die Einstellungen gelten ab sofort."),
  ).toBeVisible();

  await expect(
    page.getByText(/laden Sie unter sys → Organisation hoch/),
  ).toBeVisible();
  await axe(page, "Einstellungen Karriereportal");

  // Seit 0.5.5 liegen beide Logos unter sys → Organisation (Technische Anforderungen VAMIREO)
  await page.goto("/app/admin/organisation");
  await expect(
    page.getByRole("heading", { name: "Organisation", level: 1 }),
  ).toBeVisible();
  await page
    .locator("#portal-logo-file")
    .setInputFiles({ name: "logo.png", mimeType: "image/png", buffer: PNG });
  await expect(
    page.getByText("Das Logo des Karriereportals wurde gespeichert."),
  ).toBeVisible();
  await expect(
    page.getByRole("img", { name: "Aktuelles Logo des Karriereportals" }),
  ).toBeVisible();
  await axe(page, "Organisation mit Logos");
  expect(problems).toEqual([]);
});

for (const scheme of ["light", "dark"] as const) {
  test(`Karriereportal: Stellen als Leisten, Datenschutz-Leiste und Fußzeile (${scheme === "light" ? "hell" : "dunkel"}, mobil)`, async ({
    browser,
  }) => {
    const ctx = await browser.newContext({
      viewport: { width: 390, height: 844 },
      colorScheme: scheme,
    });
    const page = await ctx.newPage();
    const problems = watchProblems(page);
    await page.goto("/karriere/");
    await expect(
      page.getByRole("heading", { name: "Unsere Stellenangebote", level: 1 }),
    ).toBeVisible();
    await expect(page.getByText(INTRO)).toBeVisible();
    const logo = page.getByRole("banner").getByRole("img", { name: COMPANY });
    await expect(logo).toBeVisible();
    expect(
      await logo.evaluate((img: HTMLImageElement) => img.naturalWidth),
    ).toBe(2);
    await expect(
      page
        .getByRole("navigation", { name: "Hauptnavigation" })
        .getByRole("link", { name: "Stellenangebote" }),
    ).toHaveAttribute("aria-current", "page");
    await axe(page, `Stellenübersicht (${scheme})`);

    // Aufklappen per Tastatur (natives details/summary)
    const summary = page.locator("summary", { hasText: JOB_TITLE });
    await summary.focus();
    await page.keyboard.press("Enter");
    const item = page.locator("details", { has: summary });
    await expect(item).toHaveAttribute("open", "");
    await expect(
      item.getByRole("link", { name: `Jetzt bewerben: ${JOB_TITLE}` }),
    ).toBeVisible();
    await expect(item.getByText("Dokumentation und Teamarbeit")).toBeVisible();
    await axe(page, `Aufgeklappte Stelle (${scheme})`);
    await page.keyboard.press("Enter");
    await expect(item).not.toHaveAttribute("open", "");

    const privacy = page.locator("summary", {
      hasText:
        "Hinweise zum Datenschutz in Bezug auf Ihre Bewerbungsunterlagen",
    });
    await privacy.click();
    await expect(
      page.getByRole("link", { name: "Datenschutzhinweise als eigene Seite" }),
    ).toBeVisible();
    await axe(page, `Datenschutz-Leiste (${scheme})`);

    const legal = page.getByRole("navigation", { name: "Weitere Verweise" });
    await expect(legal.getByRole("link", { name: "Impressum" })).toBeVisible();
    await expect(page.getByRole("contentinfo")).toContainText(`© ${COMPANY}`);

    await item.locator("summary").click();
    await item
      .getByRole("link", { name: `Jetzt bewerben: ${JOB_TITLE}` })
      .click();
    await expect(page).toHaveURL(/\/bewerben$/);
    await axe(page, `Bewerbungsformular im neuen Rahmen (${scheme})`);
    expect(problems).toEqual([]);
    await ctx.close();
  });
}
