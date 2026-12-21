import { existsSync, readFileSync } from "node:fs";
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

// Version 0.3.1: Software-Info, Handbuch, WYSIWYG-Editor, Impressum, Datenschutzseite und Firmenkopf
// im Karriereportal. Läuft nach phase1–phase3 gegen denselben frischen Stack. Alle Daten sind fiktiv.

const ADMIN = process.env.E2E_ADMIN_USER ?? "admin";
const ADMIN_PW = process.env.E2E_ADMIN_PASSWORD ?? "";
const BASE = process.env.E2E_BASE_URL ?? "http://127.0.0.1:8480";
const ORIGIN = new URL(BASE).origin;
const STATE_FILE = new URL("../.state/admin.json", import.meta.url);
const FB_USER = "e2e.fachbereich";
const FB_PW = "Fachbereich-Passwort-E2E-2026-neu";
const DSB_USER = "e2e.datenschutz";
const DSB_PW = "Datenschutz-Passwort-E2E-2026";
const COMPANY = "Musterträger gGmbH (fiktiv)";
const MAILPIT = process.env.E2E_MAILPIT_URL ?? "http://127.0.0.1:18025";
// laufende Version: Update-Mitteilung und Software-Info richten sich nach ihr, nicht nach 0.3.1
const VERSION = readFileSync(
  new URL("../../VERSION", import.meta.url),
  "utf8",
).trim();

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

async function login(page: Page, user: string, password: string) {
  await page.goto("/app/");
  await page.getByRole("button", { name: "Lokales Konto" }).click();
  await page.getByLabel("Benutzername").fill(user);
  // Die Anmeldebremse von nginx (10/min je IP) greift bei der schnellen Testfolge;
  // dann wie ein Mensch kurz warten und erneut anmelden.
  for (let attempt = 0; attempt < 4; attempt++) {
    await page.getByLabel("Passwort", { exact: true }).fill(password);
    const response = page.waitForResponse((r) =>
      r.url().endsWith("/auth/login"),
    );
    await page.getByRole("button", { name: "Anmelden" }).click();
    if ((await response).status() !== 429) return;
    await expect(
      page.getByText(/Zu viele Anfragen in kurzer Zeit/),
    ).toBeVisible();
    await page.waitForTimeout(7_000);
  }
  throw new Error("Anmeldung wiederholt durch die Anmeldebremse abgewiesen");
}

async function adminLogin(page: Page) {
  if (!existsSync(STATE_FILE))
    throw new Error("phase1.spec.ts muss vorher laufen.");
  const state = JSON.parse(readFileSync(STATE_FILE, "utf8")) as {
    recovery: string[];
  };
  await login(page, ADMIN, ADMIN_PW);
  await page.getByLabel("Code").fill(state.recovery[2]!);
  await page.getByRole("button", { name: "Bestätigen" }).click();
  await expect(page.getByRole("heading", { name: /Willkommen/ })).toBeVisible();
}

async function call<T = unknown>(
  page: Page,
  method: string,
  path: string,
  body?: unknown,
) {
  return page.evaluate(
    async ([m, p, b]) => {
      const me = await (await fetch("/api/internal/v1/auth/me")).json();
      const res = await fetch(`/api/internal/v1${p}`, {
        method: m as string,
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": me.csrf_token,
        },
        body: b === undefined ? undefined : JSON.stringify(b),
      });
      return {
        status: res.status,
        data: (await res.json().catch(() => null)) as unknown,
      };
    },
    [method, path, body] as const,
  ) as Promise<{ status: number; data: T }>;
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

test("Administration: Anschrift der Gesellschaft, Datenschutzbeauftragte, Software-Info und Handbuch", async ({
  page,
}) => {
  const problems = watchProblems(page);
  await adminLogin(page);
  const units = await call<{ id: string; name: string; version: number }[]>(
    page,
    "GET",
    "/admin/org-units",
  );
  const company = units.data.find((u) => u.name === COMPANY)!;
  const patched = await call(page, "PATCH", `/admin/org-units/${company.id}`, {
    version: company.version,
    street: "Musterstraße 1",
    postal_code: "06484",
    city: "Musterstadt",
    phone: "+49 3946 000000",
    email: "karriere@example.org",
    website: "https://www.example.org",
  });
  expect(patched.status, JSON.stringify(patched.data)).toBe(200);

  const user = await call<{ id: string }>(page, "POST", "/admin/users", {
    username: DSB_USER,
    first_name: "Dana",
    last_name: "Datenschutz",
    email: "dana.datenschutz@example.org",
    password: DSB_PW,
  });
  expect(user.status).toBe(201);
  const roles = await call<{ id: string; key: string }[]>(
    page,
    "GET",
    "/admin/roles",
  );
  const role = roles.data.find((r) => r.key === "datenschutzbeauftragter")!;
  const grant = await call(page, "POST", `/admin/users/${user.data.id}/roles`, {
    role_id: role.id,
    scope_type: "global",
    reason: "E2E-Test: Pflege von Datenschutzhinweisen und Impressum",
  });
  expect(grant.status, JSON.stringify(grant.data)).toBe(201);

  // Organisationsformular zeigt die Kontaktfelder
  await page.goto("/app/admin/organisation");
  await page.getByRole("button", { name: COMPANY }).first().click();
  await expect(page.getByLabel("Ort", { exact: true })).toHaveValue("Musterstadt");
  await axe(page, "Organisation mit Anschrift");

  // Update-Mitteilung: Der E-Mail-Versand wurde in Phase 2 eingerichtet (Mailpit, Simulation);
  // danach meldet der Hintergrunddienst die laufende Version einmal an alle Mitarbeitenden.
  const updateMails = async () => {
    const res = await fetch(`${MAILPIT}/api/v1/messages?limit=200`);
    const body = (await res.json()) as {
      messages: { Subject: string; To: { Address: string }[] }[];
    };
    return body.messages
      .filter((m) => m.Subject === `VAMIREO.recruiting ${VERSION}: Neuerungen`)
      .map((m) => m.To[0]!.Address);
  };
  await expect
    .poll(updateMails, { timeout: 60_000 })
    .toContain("paula.personaltest@example.org");
  const once = await updateMails();
  expect(new Set(once).size).toBe(once.length); // je Person genau einmal
  await page.goto("/app/admin/einstellungen");
  const group = page.getByRole("group", { name: "Update-Mitteilungen" });
  await expect(
    group.getByRole("checkbox", { name: /bei einer neuen Version per E-Mail/ }),
  ).toBeChecked();
  await expect(
    group.getByText(`Zuletzt gemeldet: Version ${VERSION}`, { exact: false }),
  ).toBeVisible();
  await axe(page, "Einstellungen mit Update-Mitteilungen");

  // Info-Gruppe im Systembereich
  await page.goto("/app/admin/software-info");
  await expect(
    page.getByRole("heading", { name: "Software-Info", level: 1 }),
  ).toBeVisible();
  await expect(page.getByText(VERSION, { exact: true })).toBeVisible();
  await expect(page.getByText("Version 0.3.0", { exact: true })).toBeVisible();
  const sys = page.getByRole("navigation", { name: "Systemverwaltung" });
  await expect(
    sys.getByRole("link", { name: "Software-Info" }),
  ).toHaveAttribute("aria-current", "page");
  await axe(page, "Software-Info");

  await sys.getByRole("link", { name: "Handbuch" }).click();
  await expect(
    page.getByRole("heading", { name: "Benutzerhandbuch", level: 1 }),
  ).toBeVisible();
  const toc = page.getByRole("navigation", { name: "Inhalt" });
  await toc.getByRole("link", { name: /Bewerberportal/ }).click();
  await expect(page).toHaveURL(/#2-bewerberportal/);
  await axe(page, "Benutzerhandbuch");
  await page.getByRole("link", { name: "Administrationshandbuch" }).click();
  await expect(
    page.getByRole("heading", { name: "Administrationshandbuch", level: 1 }),
  ).toBeVisible();
  await axe(page, "Administrationshandbuch");
  // Schmale Ansicht: breite Tabellen scrollen und müssen per Tastatur
  // erreichbar sein (in der CI zuerst aufgefallen).
  await page.setViewportSize({ width: 800, height: 900 });
  await axe(page, "Administrationshandbuch schmal");
  expect(problems).toEqual([]);
});

test("Datenschutzbeauftragte veröffentlicht das Impressum mit dem Editor", async ({
  page,
}) => {
  const problems = watchProblems(page);
  await login(page, DSB_USER, DSB_PW);
  await expect(
    page.getByRole("heading", { name: "Passwort ändern" }),
  ).toBeVisible();
  await page.getByLabel("Aktuelles Passwort").fill(DSB_PW);
  await page
    .getByLabel("Neues Passwort", { exact: true })
    .fill(`${DSB_PW}-neu`);
  await page.getByLabel("Neues Passwort wiederholen").fill(`${DSB_PW}-neu`);
  await page.getByRole("button", { name: "Passwort ändern" }).click();
  await expect(
    page.getByRole("heading", { name: /Willkommen, Dana/ }),
  ).toBeVisible();

  await page.goto("/app/admin/datenschutz");
  await expect(
    page.getByRole("heading", { name: "Datenschutz und Impressum", level: 1 }),
  ).toBeVisible();
  const card = page.getByRole("region", {
    name: "Impressum des Karriereportals",
  });
  await expect(
    card.getByText(/Noch keine Fassung veröffentlicht/),
  ).toBeVisible();
  const editor = card.getByRole("textbox", { name: "Text" });
  await expect(editor).toBeVisible();
  await axe(page, "Datenschutz und Impressum");

  const toolbar = card.getByRole("toolbar", { name: "Formatierung: Text" });
  await editor.click();
  await toolbar
    .getByRole("button", { name: "Überschrift", exact: true })
    .click();
  await page.keyboard.type("Angaben gemäß § 5 DDG");
  await page.keyboard.press("Enter");
  await page.keyboard.type(
    "Musterträger gGmbH (fiktiv), Musterstraße 1, 06484 Musterstadt. ",
  );
  await toolbar.getByRole("button", { name: "Fett" }).click();
  await page.keyboard.type("Vertreten durch die Geschäftsführung (fiktiv).");
  await toolbar.getByRole("button", { name: "Fett" }).click();
  await expect(toolbar.getByRole("button", { name: "Fett" })).toHaveAttribute(
    "aria-pressed",
    "false",
  );

  await card
    .getByRole("button", { name: "Als neue Fassung veröffentlichen" })
    .click();
  await page
    .getByRole("dialog", { name: "Bitte bestätigen" })
    .getByRole("button", { name: "Bestätigen" })
    .click();
  await expect(
    card.getByText(/Aktuelle Fassung 1, veröffentlicht/),
  ).toBeVisible();
  expect(problems).toEqual([]);
});

test("Karriereportal: Firmenkopf, Impressum und Datenschutz in der Fußzeile (mobil)", async ({
  browser,
}) => {
  const ctx = await browser.newContext({
    viewport: { width: 390, height: 844 },
  });
  const page = await ctx.newPage();
  const problems = watchProblems(page);
  await page.goto("/karriere/");
  const header = page.getByRole("banner");
  await expect(header.getByText(COMPANY)).toBeVisible();
  await expect(
    header.getByText("Musterstraße 1, 06484 Musterstadt"),
  ).toBeVisible();
  await expect(
    header.getByRole("link", { name: "karriere@example.org" }),
  ).toHaveAttribute("href", "mailto:karriere@example.org");
  await axe(page, "Portal mit Firmenkopf");

  const legal = page.getByRole("navigation", { name: "Weitere Verweise" });
  await legal.getByRole("link", { name: "Impressum" }).click();
  await expect(page).toHaveURL(/\/karriere\/impressum$/);
  await expect(
    page.getByRole("heading", { name: "Impressum", level: 1 }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Angaben gemäß § 5 DDG" }),
  ).toBeVisible();
  await expect(page.locator(".richtext strong")).toHaveText(
    "Vertreten durch die Geschäftsführung (fiktiv).",
  );
  await axe(page, "Impressum");

  await legal.getByRole("link", { name: "Datenschutz" }).click();
  await expect(
    page.getByRole("heading", {
      name: "Datenschutzhinweise für Bewerberinnen und Bewerber",
      level: 1,
    }),
  ).toBeVisible();
  await expect(page.getByText(/noch nicht freigegeben/)).toBeVisible();
  await axe(page, "Datenschutzseite");
  expect(problems).toEqual([]);
  await ctx.close();
});

test("Fachbereich sieht im Systembereich nur Software-Info und Handbuch", async ({
  page,
}) => {
  const problems = watchProblems(page);
  await login(page, FB_USER, FB_PW);
  await expect(
    page.getByRole("heading", { name: /Willkommen, Fritz/ }),
  ).toBeVisible();
  await page
    .getByRole("navigation", { name: "Anwendungen" })
    .getByRole("link", { name: "sys" })
    .click();
  await expect(page).toHaveURL(/\/app\/admin\/software-info$/);
  const sys = page.getByRole("navigation", { name: "Systemverwaltung" });
  await expect(sys.getByRole("link")).toHaveText(["Software-Info", "Handbuch"]);
  await page.goto("/app/admin/benutzer");
  await expect(page).toHaveURL(/\/app\/?$/); // ohne Recht zurück zur Übersicht
  expect(problems).toEqual([]);
});
