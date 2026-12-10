import { existsSync, readFileSync } from "node:fs";
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

// Phase 3: Bewerbungsablauf. Läuft nach phase1/phase2.spec.ts gegen denselben frischen Stack
// (Mailpit als simulierter Mailserver). Alle Personen- und Bewerberdaten sind fiktiv.

const ADMIN = process.env.E2E_ADMIN_USER ?? "admin";
const ADMIN_PW = process.env.E2E_ADMIN_PASSWORD ?? "";
const BASE = process.env.E2E_BASE_URL ?? "http://127.0.0.1:8480";
const ORIGIN = new URL(BASE).origin;
const MAILPIT = process.env.E2E_MAILPIT_URL ?? "http://127.0.0.1:18025";
const STATE_FILE = new URL("../.state/admin.json", import.meta.url);
const HR_USER = "e2e.personal";
const HR_PW = "Personal-Passwort-E2E-2026-neu";
const FB_USER = "e2e.fachbereich";
const FB_PW = "Fachbereich-Passwort-E2E-2026";
const UNIT = "Wohnstätte Musterweg (fiktiv)";

test.describe.configure({ mode: "serial" });
let appId = "";
let appNumber = "";

function watchProblems(page: Page) {
  const problems: string[] = [];
  page.on("console", (m) => {
    if (m.type() === "error" && !m.text().startsWith("Failed to load resource")) problems.push(m.text());
  });
  page.on("request", (r) => {
    const url = new URL(r.url());
    if (url.protocol.startsWith("http") && url.origin !== ORIGIN) problems.push(`Externe Anfrage: ${r.url()}`);
  });
  return problems;
}

async function login(page: Page, user: string, password: string) {
  await page.goto("/app/");
  await page.getByRole("button", { name: "Lokales Konto" }).click();
  await page.getByLabel("Benutzername").fill(user);
  await page.getByLabel("Passwort", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Anmelden" }).click();
}

async function adminLogin(page: Page) {
  if (!existsSync(STATE_FILE)) throw new Error("phase1.spec.ts muss vorher laufen.");
  const state = JSON.parse(readFileSync(STATE_FILE, "utf8")) as { recovery: string[] };
  await login(page, ADMIN, ADMIN_PW);
  await page.getByLabel("Code").fill(state.recovery[1]!);
  await page.getByRole("button", { name: "Bestätigen" }).click();
  await expect(page.getByRole("heading", { name: /Willkommen/ })).toBeVisible();
}

async function call<T = unknown>(page: Page, method: string, path: string, body?: unknown) {
  return page.evaluate(
    async ([m, p, b]) => {
      const me = await (await fetch("/api/internal/v1/auth/me")).json();
      const res = await fetch(`/api/internal/v1${p}`, {
        method: m as string,
        headers: { "Content-Type": "application/json", "X-CSRF-Token": me.csrf_token },
        body: b === undefined ? undefined : JSON.stringify(b),
      });
      return { status: res.status, data: (await res.json().catch(() => null)) as unknown };
    },
    [method, path, body] as const,
  ) as Promise<{ status: number; data: T }>;
}

async function axe(page: Page, label: string) {
  const result = await new AxeBuilder({ page })
    .withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"])
    .analyze();
  const issues = result.violations.map(
    (v) => `${label}: ${v.id} ${v.help} – ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`,
  );
  expect(issues).toEqual([]);
}

test("Einrichtung: Fachbereich mit Fachbereichsleitung (zuweisungsbezogen)", async ({ page }) => {
  await adminLogin(page);
  const units = await call<{ id: string; name: string }[]>(page, "GET", "/admin/org-units");
  const company = units.data.find((u) => u.name === "Musterträger gGmbH (fiktiv)")!;
  const unit = await call<{ id: string }>(page, "POST", "/admin/org-units", {
    type: "fachbereich",
    name: UNIT,
    code: "MT-WM",
    parent_id: company.id,
  });
  expect(unit.status, JSON.stringify(unit.data)).toBe(201);
  const user = await call<{ id: string }>(page, "POST", "/admin/users", {
    username: FB_USER,
    first_name: "Fritz",
    last_name: "Fachtest",
    email: "fritz.fachtest@example.org",
    password: FB_PW,
  });
  expect(user.status).toBe(201);
  const roles = await call<{ id: string; key: string }[]>(page, "GET", "/admin/roles");
  const role = roles.data.find((r) => r.key === "fachbereichsleitung")!;
  const grant = await call(page, "POST", `/admin/users/${user.data.id}/roles`, {
    role_id: role.id,
    scope_type: "assigned",
    reason: "E2E-Test: Fachbereichsleitung für zugewiesene Bewerbungen",
  });
  expect(grant.status).toBe(201);
  const member = await call(page, "POST", `/admin/org-units/${unit.data.id}/members`, {
    user_id: user.data.id,
    function: "verantwortlich",
  });
  expect(member.status, JSON.stringify(member.data)).toBe(201);

  // sys: Feiertage und Fristen (WCAG)
  await page.goto("/app/admin/feiertage");
  await expect(page.getByRole("heading", { name: "Feiertage" })).toBeVisible();
  await expect(page.getByRole("cell", { name: "Tag der Deutschen Einheit", exact: true })).toBeVisible();
  await axe(page, "Feiertage");
  await page.goto("/app/admin/fristen");
  await expect(page.getByRole("heading", { name: "Fristen und Eskalation" })).toBeVisible();
  await axe(page, "Fristen");
  // Administration ohne fachliche Rechte sieht keine Kennzahlen (CLAUDE.md Regel 5)
  await page.goto("/app/");
  await expect(page.getByText("Aktive Bewerbungen")).toHaveCount(0);
});

test("Personalabteilung: Kennzahlen, Tafel per Tastatur, Prüfung und Weiterleitung mit Passbild (WF-02, WF-03, DB-02)", async ({
  page,
}) => {
  const problems = watchProblems(page);
  await login(page, HR_USER, HR_PW);
  await expect(page.getByRole("heading", { name: /Willkommen, Paula/ })).toBeVisible();
  await expect(page.getByText("Aktive Bewerbungen", { exact: true })).toBeVisible();
  await axe(page, "Startseite mit Kennzahlen");

  const list = await call<{ id: string; number: string }[]>(page, "GET", "/applications?status=neu_eingegangen");
  for (const a of list.data) {
    const d = await call<{ email: string | null }>(page, "GET", `/applications/${a.id}`);
    if (d.data.email) {
      appId = a.id;
      appNumber = a.number;
      break;
    }
  }
  expect(appId).not.toBe("");

  await page.goto("/app/bewerbungen?view=tafel");
  await expect(page.getByRole("heading", { name: /Neu eingegangen/ })).toBeVisible();
  await axe(page, "Tafel");
  const change = page.getByRole("button", { name: `Status ändern für ${appNumber}` });
  await change.focus();
  await page.keyboard.press("Enter");
  const menu = page.getByRole("dialog", { name: `${appNumber}: Status ändern` });
  await expect(menu).toBeVisible();
  await menu.getByRole("button", { name: /Prüfung beginnen/ }).click();
  const dlg = page.getByRole("dialog", { name: "Prüfung beginnen" });
  await dlg.getByRole("button", { name: "Ausführen" }).click();
  await expect(dlg).toBeHidden();
  await expect(page.getByRole("heading", { name: /In Prüfung/ })).toBeVisible();

  await page.goto(`/app/bewerbungen/${appId}`);
  await expect(page.locator(".page-head .badge")).toHaveText("In Prüfung");
  await page.getByRole("button", { name: "An Fachbereich weiterleiten" }).click();
  const assign = page.getByRole("dialog", { name: "Weiterleiten" });
  await assign.getByLabel("Suche").fill("Musterweg");
  await assign.getByRole("checkbox", { name: new RegExp(UNIT.replace(/[()]/g, "\\$&")) }).check();
  await axe(page, "Weiterleitungsdialog");
  await assign.getByRole("button", { name: /Weiterleiten \(1\)/ }).click();
  await expect(assign).toBeHidden();
  await expect(page.locator(".page-head .badge")).toHaveText("Im Fachbereich");
  const panel = page.getByRole("region", { name: "Weiterleitungen und Entscheidungen" });
  await expect(panel.getByText(UNIT)).toBeVisible();
  await expect(panel.getByLabel("Zuständige Personen").getByText("Fritz Fachtest")).toBeVisible();
  await axe(page, "Akte im Fachbereich");
  expect(problems).toEqual([]);
});

test("Fachbereich: Entscheidung mit drei gleichrangigen Optionen (WF-04, AT-09)", async ({ page }) => {
  const problems = watchProblems(page);
  await login(page, FB_USER, FB_PW);
  await expect(page.getByRole("heading", { name: "Passwort ändern" })).toBeVisible();
  await page.getByLabel("Aktuelles Passwort").fill(FB_PW);
  await page.getByLabel("Neues Passwort", { exact: true }).fill(`${FB_PW}-neu`);
  await page.getByLabel("Neues Passwort wiederholen").fill(`${FB_PW}-neu`);
  await page.getByRole("button", { name: "Passwort ändern" }).click();
  await expect(page.getByRole("heading", { name: /Willkommen, Fritz/ })).toBeVisible();
  // Aufgabe „sichten“ für Mitglieder der Einheit
  await expect(page.getByRole("link", { name: appNumber, exact: true }).first()).toBeVisible();

  await page.goto(`/app/bewerbungen/${appId}`);
  await page.getByRole("button", { name: "Entscheidung abgeben" }).click();
  const dlg = page.getByRole("dialog", { name: "Entscheidung abgeben" });
  const options = dlg.getByRole("radio");
  await expect(options).toHaveCount(3);
  for (const o of await options.all()) await expect(o).not.toBeChecked(); // keine Vorauswahl
  await dlg.getByRole("radio", { name: /Einladung/ }).check();
  await dlg.getByLabel("Terminvorschläge").fill("Dienstag oder Donnerstag vormittags");
  await axe(page, "Entscheidungsdialog");
  await dlg.getByRole("button", { name: "Entscheidung speichern" }).click();
  await expect(dlg).toBeHidden();
  await expect(page.locator(".page-head .badge")).toHaveText("Einladung vorgeschlagen");
  expect(problems).toEqual([]);
});

test("Personalabteilung: Einladung mit Vorschau senden; Status erst nach Übergabe (AT-11, AT-16, Simulation)", async ({
  page,
}) => {
  test.setTimeout(120_000);
  const problems = watchProblems(page);
  await login(page, HR_USER, HR_PW);
  await expect(page.getByRole("heading", { name: /Willkommen, Paula/ })).toBeVisible();
  await page.goto(`/app/bewerbungen/${appId}`);
  await expect(page.getByText("Dienstag oder Donnerstag vormittags", { exact: false })).toBeVisible();
  await page.getByRole("button", { name: "Einladung versenden" }).click();
  const dlg = page.getByRole("dialog", { name: "Einladung versenden" });
  const start = new Date(Date.now() + 14 * 24 * 3600 * 1000);
  const local = `${start.toISOString().slice(0, 10)}T10:00`;
  await dlg.getByLabel("Beginn").fill(local);
  await dlg.getByLabel("Ort", { exact: true }).fill("Musterweg 1, Besprechungsraum");
  await expect(dlg.getByRole("button", { name: "Senden" })).toBeDisabled(); // erst nach Vorschau
  await dlg.getByRole("button", { name: "Vorschau erzeugen" }).click();
  await expect(dlg.getByLabel("Betreff")).toHaveValue(/Einladung zum Vorstellungsgespräch/);
  await expect(dlg.getByLabel("Text")).toHaveValue(/Musterweg 1, Besprechungsraum/);
  await axe(page, "Versanddialog mit Vorschau");
  await dlg.getByRole("button", { name: "Senden" }).click();
  await expect(dlg).toBeHidden();

  // Übergabe an Mailpit durch den Worker; danach Status „Eingeladen“
  await expect(async () => {
    await page.reload();
    await expect(page.locator(".page-head .badge")).toHaveText("Eingeladen", { timeout: 1000 });
  }).toPass({ timeout: 90_000, intervals: [2000] });
  const res = await fetch(`${MAILPIT}/api/v1/messages?limit=50`);
  const msgs = ((await res.json()) as { messages: { Subject: string }[] }).messages;
  expect(msgs.some((m) => m.Subject.startsWith("Einladung zum Vorstellungsgespräch"))).toBe(true);
  await expect(page.getByRole("heading", { name: "Statusverlauf" })).toBeVisible();
  await expect(page.getByText(/Eingeladen \(T12\)/)).toBeVisible();

  await page.goto("/app/kalender");
  await expect(page.getByRole("heading", { name: "Kalender", level: 1 })).toBeVisible();
  await axe(page, "Kalender");
  expect(problems).toEqual([]);
});
