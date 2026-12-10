import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { expect, test, type Page } from "@playwright/test";
import { totp } from "./totp";

const ADMIN = process.env.E2E_ADMIN_USER ?? "admin";
const ADMIN_PW = process.env.E2E_ADMIN_PASSWORD ?? "";
const ORIGIN = new URL(process.env.E2E_BASE_URL ?? "http://127.0.0.1:8480").origin;
const ORIGINAL_LOGO = new URL("../../assets/branding/vamireo-recruiting-logo-original.webp", import.meta.url);

const STATE_DIR = new URL("../.state/", import.meta.url);
const STATE_FILE = new URL("admin.json", STATE_DIR);
// Gültiges PNG (1 × 1 Pixel, fiktives Profilbild)
const PNG_1PX = Buffer.from(
  "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkqPtfDwAEgAH/1ZGs2gAAAABJRU5ErkJggg==",
  "base64",
);

test.describe.configure({ mode: "serial" });
let adminSecret = "";
let recoveryCode = "";

function watchProblems(page: Page) {
  const problems: string[] = [];
  page.on("console", (m) => {
    // Erwartete 401/403-Antworten erscheinen als "Failed to load resource" – CSP-Verstöße u. Ä. nicht.
    if (m.type() === "error" && !m.text().startsWith("Failed to load resource")) problems.push(m.text());
  });
  page.on("request", (r) => {
    const url = new URL(r.url());
    if (url.protocol.startsWith("http") && url.origin !== ORIGIN)
      problems.push(`Externe Anfrage: ${r.url()}`);
  });
  return problems;
}

/** Anfrage aus dem Browser heraus (mit dem echten Sitzungs-Cookie). */
async function apiStatus(page: Page, path: string): Promise<number> {
  return page.evaluate(async (p) => (await fetch(p, { credentials: "same-origin" })).status, path);
}

async function login(page: Page, user: string, password: string, kind: "local" | "ldap" = "local") {
  await page.goto("/app/");
  if (kind === "local") await page.getByRole("button", { name: "Lokales Konto" }).click();
  await page.getByLabel("Benutzername").fill(user);
  await page.getByLabel("Passwort", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Anmelden" }).click();
}

test("Anmeldeseite zeigt das Original-Logo unverändert und lädt nichts Externes (UI-01, AT-36)", async ({ page }) => {
  const problems = watchProblems(page);
  await page.goto("/app/");
  await expect(page.getByRole("heading", { name: "Anmelden" })).toBeVisible();
  const logo = page.getByRole("img", { name: "VAMIREO.recruiting" });
  await expect(logo).toBeVisible();
  const src = await logo.getAttribute("src");
  const res = await page.request.get(src!);
  expect(Buffer.from(await res.body()).equals(readFileSync(ORIGINAL_LOGO))).toBe(true);
  await expect(page.getByRole("button", { name: "Unternehmenskonto" })).toHaveAttribute("aria-pressed", "true");
  expect(problems).toEqual([]);
});

test("Falsche Anmeldedaten: neutrale Meldung", async ({ page }) => {
  await login(page, ADMIN, "falsches-Passwort-123");
  await expect(page.getByRole("alert")).toContainText("Anmeldung fehlgeschlagen");
});

test("Administrator: Pflicht zur Zwei-Faktor-Anmeldung, danach Administration ohne Bewerberzugriff (AT-42)", async ({ page }) => {
  const problems = watchProblems(page);
  await login(page, ADMIN, ADMIN_PW);
  await expect(page.getByRole("heading", { name: "Zwei-Faktor-Anmeldung einrichten" })).toBeVisible();
  await page.getByRole("button", { name: "Einrichtung starten" }).click();
  adminSecret = (await page.locator("code").first().innerText()).trim();
  await page.getByLabel("Code aus der App").fill(totp(adminSecret));
  await page.getByRole("button", { name: "Aktivieren" }).click();
  await expect(page.locator(".codes li")).toHaveCount(8);
  const codes = (await page.locator(".codes li").allInnerTexts()).map((c) => c.trim());
  recoveryCode = codes[0]!;
  // Für die folgenden Testdateien (Phase 2): TOTP-Geheimnis und unverbrauchte Wiederherstellungscodes
  mkdirSync(STATE_DIR, { recursive: true });
  writeFileSync(STATE_FILE, JSON.stringify({ secret: adminSecret, recovery: codes.slice(1) }));
  await page.getByRole("button", { name: /Codes gesichert/ }).click();
  await expect(page.getByRole("heading", { name: /Willkommen/ })).toBeVisible();
  await expect(page.getByText("Administrationsrechte umfassen keinen Zugriff auf Bewerbungen")).toBeVisible();
  // Fachlicher Bereich ohne Bewerbungen; Verwaltung liegt im Bereich „sys“ mit aufklappbaren Gruppen.
  const nav = page.getByRole("navigation", { name: "Hauptnavigation" });
  await expect(nav.getByRole("link", { name: "Übersicht" })).toBeVisible();
  await expect(nav.getByRole("button", { name: /Bewerbungen|Stellen/ })).toHaveCount(0);
  await page.getByRole("navigation", { name: "Anwendungen" }).getByRole("link", { name: "sys" }).click();
  await expect(page.getByRole("heading", { name: "Benutzer", exact: true })).toBeVisible();
  const sys = page.getByRole("navigation", { name: "Systemverwaltung" });
  for (const item of ["Benutzer", "Rollen und Rechte", "Organisation", "LDAP / Active Directory"])
    await expect(sys.getByRole("link", { name: item })).toBeVisible();
  const group = sys.getByRole("button", { name: "System" });
  await expect(group).toHaveAttribute("aria-expanded", "false");
  await expect(sys.getByRole("link", { name: "Audit-Protokoll" })).toBeHidden();
  await group.click();
  await expect(group).toHaveAttribute("aria-expanded", "true");
  await expect(sys.getByRole("link", { name: "Audit-Protokoll" })).toBeVisible();
  await expect(page.getByRole("link", { name: /Bewerbung/ })).toHaveCount(0);
  expect(await apiStatus(page, "/api/internal/v1/applications")).toBe(403);
  expect(problems).toEqual([]);
});

test("Benutzer anlegen, Rolle mit Begründung zuweisen, Erstanmeldung mit Passwortwechsel (AT-38, AT-50)", async ({ page, browser }) => {
  await login(page, ADMIN, ADMIN_PW);
  await page.getByLabel("Code").fill(totp(adminSecret, 1));
  await page.getByRole("button", { name: "Bestätigen" }).click();
  await page.getByRole("navigation", { name: "Anwendungen" }).getByRole("link", { name: "sys" }).click();
  await page.getByRole("navigation", { name: "Systemverwaltung" }).getByRole("link", { name: "Benutzer" }).click();
  await page.getByRole("button", { name: "Lokales Konto anlegen" }).click();
  const dlg = page.getByRole("dialog");
  await dlg.getByLabel("Benutzername").fill("e2e.leitung");
  await dlg.getByLabel("Vorname").fill("Erna");
  await dlg.getByLabel("Nachname").fill("Endzuend");
  await dlg.getByLabel("Startpasswort").fill("Start-Passwort-E2E-2026");
  await dlg.getByRole("button", { name: "Anlegen" }).click();
  await expect(page.getByRole("heading", { name: "Erna Endzuend" })).toBeVisible();
  await expect(page.getByText("Keine Rollen zugewiesen – das Konto hat keine Rechte.")).toBeVisible();

  await page.getByRole("button", { name: "Rolle zuweisen" }).click();
  const rd = page.getByRole("dialog", { name: "Rolle zuweisen" });
  await rd.getByLabel("Rolle").selectOption({ label: "Geschäftsführung" });
  await rd.getByLabel("Geltungsbereich").selectOption("global");
  await rd.getByRole("button", { name: "Zuweisen" }).click();
  await expect(rd.getByRole("alert")).toContainText("Begründung");
  await rd.getByLabel("Begründung").fill("E2E-Test: Übersicht für die Geschäftsführung");
  await rd.getByRole("button", { name: "Zuweisen" }).click();
  await expect(page.getByRole("cell", { name: "Geschäftsführung", exact: true })).toBeVisible();

  const ctx = await browser.newContext();
  const other = await ctx.newPage();
  await login(other, "e2e.leitung", "Start-Passwort-E2E-2026");
  await expect(other.getByRole("heading", { name: "Passwort ändern" })).toBeVisible();
  await other.getByLabel("Aktuelles Passwort").fill("Start-Passwort-E2E-2026");
  await other.getByLabel("Neues Passwort", { exact: true }).fill("Eigenes-Passwort-E2E-2026");
  await other.getByLabel("Neues Passwort wiederholen").fill("Eigenes-Passwort-E2E-2026");
  await other.getByRole("button", { name: "Passwort ändern" }).click();
  await expect(other.getByRole("heading", { name: /Willkommen, Erna/ })).toBeVisible();
  await expect(other.getByText("Geschäftsführung", { exact: true }).first()).toBeVisible();
  await expect(other.getByRole("link", { name: "Benutzer", exact: true })).toHaveCount(0);
  // Seit 0.3.1 sieht jede Person „sys“ mit Software-Info und Handbuch, aber keine Verwaltungsseiten
  await expect(other.getByRole("navigation", { name: "Anwendungen" }).getByRole("link", { name: "sys" })).toHaveAttribute(
    "href",
    "/app/admin/software-info",
  );

  // AT-59: Entzug wirkt bei der nächsten Anfrage
  await page.getByRole("button", { name: "Entziehen" }).click();
  await page.getByRole("dialog", { name: "Bitte bestätigen" }).getByRole("button", { name: "Bestätigen" }).click();
  await expect(page.getByText("Keine Rollen zugewiesen – das Konto hat keine Rechte.")).toBeVisible();
  expect(await apiStatus(other, "/api/internal/v1/applications")).toBe(403);
  await ctx.close();
});

test("Kopfzeile: Benutzereinstellungen mit Profilbild, Designwechsel und Abmelden über das Benutzermenü", async ({ page }) => {
  const problems = watchProblems(page);
  await login(page, ADMIN, ADMIN_PW);
  // Wiederherstellungscode statt TOTP: der aktuelle Code ist im selben Zeitfenster bereits verbraucht.
  await page.getByLabel("Code").fill(recoveryCode);
  await page.getByRole("button", { name: "Bestätigen" }).click();
  await expect(page.getByRole("heading", { name: /Willkommen/ })).toBeVisible();
  const header = page.getByRole("banner");
  await expect(header.getByText("Lebenshilfe Harzkreis-Quedlinburg gGmbH")).toBeVisible();
  await expect(header.getByRole("button", { name: "Benachrichtigungen" })).toBeVisible();

  // Profilbild über die Benutzereinstellungen (Zahnrad)
  await header.getByRole("link", { name: "Benutzereinstellungen" }).click();
  await expect(page.getByRole("heading", { name: "Benutzereinstellungen" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Bild hochladen" })).toBeVisible();
  await page.locator("#avatar-file").setInputFiles({ name: "profil.png", mimeType: "image/png", buffer: PNG_1PX });
  await expect(page.getByText("Das Profilbild wurde gespeichert.")).toBeVisible();
  await expect(header.locator("img.avatar")).toHaveAttribute("src", /\/auth\/me\/avatar\?v=/);

  // Benutzermenü: Design umschalten und abmelden
  const menuButton = header.getByRole("button", { name: /Ada Admintest/ });
  await menuButton.click();
  await expect(menuButton).toHaveAttribute("aria-expanded", "true");
  await page.getByRole("button", { name: "Dunkles Design" }).click();
  await expect(page.locator("html")).toHaveAttribute("data-theme", "dark");
  await page.keyboard.press("Escape");
  await expect(menuButton).toHaveAttribute("aria-expanded", "false");
  await expect(menuButton).toBeFocused();
  expect(problems).toEqual([]);
  await menuButton.click();
  await page.getByRole("button", { name: "Abmelden" }).click();
  await expect(page.getByRole("heading", { name: "Anmelden" })).toBeVisible();
  expect(await apiStatus(page, "/api/internal/v1/auth/me")).toBe(401);
});
