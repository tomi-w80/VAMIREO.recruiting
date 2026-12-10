import { existsSync, readFileSync } from "node:fs";
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type FileChooser, type Page } from "@playwright/test";

// Phase 2: Bewerbungseingang. Läuft nach phase1.spec.ts gegen denselben frischen Stack
// (compose.yaml + compose.test.yaml mit Test-AD und Mailpit – beide Simulationen).
// Alle Personen- und Bewerberdaten sind fiktiv.

const ADMIN = process.env.E2E_ADMIN_USER ?? "admin";
const ADMIN_PW = process.env.E2E_ADMIN_PASSWORD ?? "";
const BASE = process.env.E2E_BASE_URL ?? "http://127.0.0.1:8480";
const ORIGIN = new URL(BASE).origin;
const MAILPIT = process.env.E2E_MAILPIT_URL ?? "http://127.0.0.1:18025";
const LDAP_HOST = process.env.E2E_LDAP_HOST ?? "test-ad";
const STATE_FILE = new URL("../.state/admin.json", import.meta.url);
const TEST_AD_CA = new URL("../../deploy/test-ad/certs/ca.crt", import.meta.url);
const HR_USER = "e2e.personal";
const HR_PW = "Personal-Passwort-E2E-2026";
const JOB_TITLE = "Heilerziehungspfleger (m/w/d) – E2E-Teststelle";
const PDF = Buffer.from(
  "%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[]/Count 0>>endobj\n" +
    "trailer<</Root 1 0 R>>\n%%EOF\n",
);

test.describe.configure({ mode: "serial" });
let applicationNumber = "";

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

async function login(page: Page, user: string, password: string, kind: "local" | "ldap" = "local") {
  await page.goto("/app/");
  if (kind === "local") await page.getByRole("button", { name: "Lokales Konto" }).click();
  await page.getByLabel("Benutzername").fill(user);
  await page.getByLabel("Passwort", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Anmelden" }).click();
}

async function adminLogin(page: Page) {
  if (!existsSync(STATE_FILE)) throw new Error("phase1.spec.ts muss vorher laufen (Admin-Zwei-Faktor-Einrichtung).");
  const state = JSON.parse(readFileSync(STATE_FILE, "utf8")) as { secret: string; recovery: string[] };
  await login(page, ADMIN, ADMIN_PW);
  await page.getByLabel("Code").fill(state.recovery[0]!);
  await page.getByRole("button", { name: "Bestätigen" }).click();
  await expect(page.getByRole("heading", { name: /Willkommen/ })).toBeVisible();
}

/** API-Aufruf aus der angemeldeten Browsersitzung (Cookie und CSRF-Token wie in der Oberfläche). */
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

/** Abruf im Browser mit dessen Sitzungs-Cookie; liefert Status, Inhaltstyp und Inhalt (Base64). */
async function fetchInPage(page: Page, url: string) {
  return page.evaluate(async (u) => {
    const res = await fetch(u, { credentials: "same-origin" });
    const bytes = new Uint8Array(await res.arrayBuffer());
    let bin = "";
    bytes.forEach((b) => (bin += String.fromCharCode(b)));
    return { status: res.status, type: res.headers.get("content-type") ?? "", body: btoa(bin) };
  }, url);
}

async function axe(page: Page, label: string) {
  const result = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa"]).analyze();
  const issues = result.violations.map(
    (v) => `${label}: ${v.id} ${v.help} – ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`,
  );
  expect(issues).toEqual([]);
}

async function mailpitMessages(): Promise<{ Subject: string; To: { Address: string }[] }[]> {
  const res = await fetch(`${MAILPIT}/api/v1/messages?limit=50`);
  return ((await res.json()) as { messages: { Subject: string; To: { Address: string }[] }[] }).messages;
}

test("Einrichtung durch die Administration: Organisation, Personalabteilung, E-Mail mit Testversand (AT-43, Simulation), LDAP", async ({ page }) => {
  await adminLogin(page);
  const units = await call<{ id: string; name: string }[]>(page, "GET", "/admin/org-units");
  expect(units.status).toBe(200);
  let company = units.data.find((u) => u.name === "Musterträger gGmbH (fiktiv)");
  if (!company) {
    const created = await call<{ id: string; name: string }>(page, "POST", "/admin/org-units", {
      type: "gesellschaft",
      name: "Musterträger gGmbH (fiktiv)",
      code: "MT",
    });
    expect(created.status).toBe(201);
    company = created.data;
  }
  const settings = await call<{ version: number }>(page, "GET", "/admin/settings");
  const saved = await call(page, "PUT", "/admin/settings", {
    version: settings.data.version,
    values: {
      app_base_url: BASE,
      organization_name: "Musterträger gGmbH (fiktiv)",
      form_min_fill_seconds: 1,
      initiative_enabled: true,
      initiative_org_unit_id: company.id,
    },
  });
  expect(saved.status).toBe(200);

  // Personalabteilung (lokales Konto, fiktiv) mit globalem Geltungsbereich – vor der
  // E-Mail-Einrichtung, damit sie die Update-Mitteilung erhält (Test in release-0.3.1.spec.ts)
  const user = await call<{ id: string }>(page, "POST", "/admin/users", {
    username: HR_USER,
    first_name: "Paula",
    last_name: "Personaltest",
    email: "paula.personaltest@example.org",
    password: HR_PW,
  });
  expect(user.status).toBe(201);
  const roles = await call<{ id: string; key: string }[]>(page, "GET", "/admin/roles");
  const hr = roles.data.find((r) => r.key === "personalabteilung")!;
  const grant = await call(page, "POST", `/admin/users/${user.data.id}/roles`, {
    role_id: hr.id,
    scope_type: "global",
    reason: "E2E-Test: Personalabteilung für den Bewerbungseingang",
  });
  expect(grant.status).toBe(201);

  // Mailpit ist ein simulierter Mailserver im internen Testnetz (keine Zustellung).
  const smtp = await call<{ version: number }>(page, "GET", "/admin/smtp");
  const smtpSaved = await call(page, "PUT", "/admin/smtp", {
    version: smtp.data.version,
    enabled: true,
    host: "mailpit",
    port: 1025,
    security: "none_internal_relay",
    confirm_unencrypted: true,
    username: null,
    password: null,
    from_address: "bewerbung@example.org",
    from_name: "Bewerbermanagement (Test)",
    reply_to: null,
    ca_certificates_pem: "",
    timeout_seconds: 20,
    max_attempts: 6,
  });
  expect(smtpSaved.status).toBe(200);
  await page.goto("/app/admin/e-mail");
  await expect(page.getByRole("heading", { name: "E-Mail-Versand" })).toBeVisible();
  await page.getByLabel("Empfänger").fill("admin-test@example.org");
  await page.getByRole("button", { name: "Testnachricht senden" }).click();
  await expect(page.getByText("Die Testnachricht wurde an den Mailserver übergeben.")).toBeVisible();

  // LDAP gegen das Test-AD (Simulation): Zertifikatsprüfung mit der Test-CA
  const ldap = await call<{ version: number; user_filter: string }>(page, "GET", "/admin/ldap");
  const ldapSaved = await call(page, "PUT", "/admin/ldap", {
    version: ldap.data.version,
    enabled: true,
    mode: "active_directory",
    server_hosts: [LDAP_HOST],
    port: 636,
    security: "ldaps",
    base_dn: "DC=testad,DC=vamireo,DC=test",
    bind_dn: "svc-recruiting@testad.vamireo.test",
    bind_password: "Test-Passwort-2026!",
    user_filter: ldap.data.user_filter, // Standardfilter für Active Directory
    access_group_dn: "CN=VAMIREO-recruiting,CN=Users,DC=testad,DC=vamireo,DC=test",
    nested_groups: true,
    active_filter: null,
    attr_username: "sAMAccountName",
    attr_directory_id: "objectGUID",
    attr_first_name: "givenName",
    attr_last_name: "sn",
    attr_email: "mail",
    ca_certificates_pem: readFileSync(TEST_AD_CA, "utf8"),
    revalidate_interval_seconds: 300,
    timeout_seconds: 5,
  });
  expect(ldapSaved.status, JSON.stringify(ldapSaved.data)).toBe(200);
});

test("LDAP-Anmeldung im Browser: Zugang über die Gruppe, aber ohne Rechte (AT-18, Simulation)", async ({ page }) => {
  await login(page, "erika.musterfrau", "Test-Passwort-2026!", "ldap");
  await expect(page.getByRole("heading", { name: "Willkommen, Erika" })).toBeVisible();
  await expect(page.getByText("Ihrem Konto sind noch keine Rollen zugewiesen.", { exact: false })).toBeVisible();
  await page.getByRole("banner").getByRole("button", { name: /Erika/ }).click();
  await expect(page.getByText("Unternehmenskonto")).toBeVisible();
  await page.getByRole("button", { name: "Abmelden" }).click();

  await login(page, "ohne.gruppe", "Test-Passwort-2026!", "ldap");
  await expect(page.getByRole("alert")).toContainText("Anmeldung fehlgeschlagen");
});

test("Personalabteilung legt eine Stelle an und veröffentlicht sie mit QR-Code (ST-01)", async ({ page }) => {
  const problems = watchProblems(page);
  await login(page, HR_USER, HR_PW);
  await expect(page.getByRole("heading", { name: "Passwort ändern" })).toBeVisible();
  await page.getByLabel("Aktuelles Passwort").fill(HR_PW);
  await page.getByLabel("Neues Passwort", { exact: true }).fill(`${HR_PW}-neu`);
  await page.getByLabel("Neues Passwort wiederholen").fill(`${HR_PW}-neu`);
  await page.getByRole("button", { name: "Passwort ändern" }).click();
  await expect(page.getByRole("heading", { name: /Willkommen, Paula/ })).toBeVisible();

  const nav = page.getByRole("navigation", { name: "Hauptnavigation" });
  await nav.getByRole("button", { name: "Stellen" }).click();
  await nav.getByRole("link", { name: "Neue Stelle" }).click();
  await page.getByLabel("Stellenbezeichnung *").fill(JOB_TITLE);
  await page.getByLabel("Zuständige Organisationseinheit *").selectOption({ label: "Musterträger gGmbH (fiktiv)" });
  await page.getByLabel("Arbeitsort *").fill("Musterstadt");
  await page.getByLabel("Beschäftigungsumfang *").fill("Teilzeit, 30 Stunden");
  // WYSIWYG-Editor (0.3.1): Absatz und Aufzählung über die Werkzeugleiste
  const description = page.getByRole("textbox", { name: "Aufgaben und Beschreibung" });
  await description.click();
  await page.keyboard.type("Begleitung und Förderung von Menschen mit Beeinträchtigung im Alltag.");
  await page.keyboard.press("Enter");
  await page
    .getByRole("toolbar", { name: "Formatierung: Aufgaben und Beschreibung" })
    .getByRole("button", { name: "Aufzählung" })
    .click();
  await page.keyboard.type("Dokumentation und Teamarbeit");
  await axe(page, "Stellenformular mit Editor");
  await page.getByRole("button", { name: "Speichern" }).click();
  await expect(page.getByRole("heading", { name: JOB_TITLE })).toBeVisible();
  await expect(page.getByText("Entwurf").first()).toBeVisible();

  await page.getByRole("button", { name: "Jetzt veröffentlichen" }).click();
  await page.getByRole("dialog", { name: "Bitte bestätigen" }).getByRole("button", { name: "Bestätigen" }).click();
  await expect(page.getByText("nimmt Bewerbungen an")).toBeVisible();
  const qr = page.getByRole("img", { name: /QR-Code/ });
  await expect(qr).toBeVisible();
  const qrRes = await fetchInPage(page, (await qr.getAttribute("src"))!);
  expect(qrRes.status).toBe(200);
  expect(qrRes.type).toContain("image/svg+xml");
  expect(await qr.evaluate((img: HTMLImageElement) => img.naturalWidth)).toBeGreaterThan(0);
  await expect(page.getByRole("link", { name: /\/karriere\/stellen\// })).toBeVisible();
  await axe(page, "Stellendetail");
  expect(problems).toEqual([]);
});

test("Online-Bewerbung mobil mit Upload, Fehlerübersicht, Eingangsnummer und Bestätigung (AT-01, AT-02, AT-06, AT-28)", async ({ browser }) => {
  const ctx = await browser.newContext({ viewport: { width: 390, height: 844 } }); // mobil (AT-41)
  const page = await ctx.newPage();
  const problems = watchProblems(page);
  await page.goto("/");
  await expect(page).toHaveURL(/\/karriere\/$/);
  await expect(page.getByRole("heading", { name: "Stellenangebote" })).toBeVisible();
  await expect(page.getByRole("link", { name: "Initiativ bewerben" })).toBeVisible();
  await axe(page, "Stellenliste");
  // Seit 0.5.1 erscheinen Stellen als aufklappbare Leisten; die Anzeige wird beim Aufklappen geladen.
  await page.locator("summary", { hasText: JOB_TITLE }).click();
  await expect(page.getByRole("listitem").filter({ hasText: /^Dokumentation und Teamarbeit$/ })).toBeVisible();
  await axe(page, "Stellenliste mit aufgeklappter Stelle");
  await page.getByRole("link", { name: `Stellenanzeige als eigene Seite: ${JOB_TITLE}` }).click();
  await expect(page.getByRole("heading", { name: JOB_TITLE })).toBeVisible();
  await expect(page.getByRole("listitem").filter({ hasText: "Dokumentation und Teamarbeit" })).toBeVisible();
  await axe(page, "Stellenseite");
  await page.getByRole("link", { name: /bewerben/i }).click();

  // Absenden ohne Angaben: Fehlerübersicht mit Sprungmarken
  await page.getByRole("button", { name: "Bewerbung absenden" }).click();
  await expect(page.getByRole("alert").first()).toBeVisible();
  await axe(page, "Formular mit Fehlern");

  await page.getByLabel("Vorname *").fill("Frieda");
  await page.getByLabel("Nachname *").fill("Fiktiva");
  await page.getByLabel("E-Mail-Adresse *").fill("frieda.fiktiva@example.org");
  await page.getByLabel("Ort").fill("Musterstadt");
  await page.locator("input[type=file]").setInputFiles({ name: "Lebenslauf_Fiktiva.pdf", mimeType: "application/pdf", buffer: PDF });
  await expect(page.getByText("Lebenslauf_Fiktiva.pdf")).toBeVisible();
  await page.getByLabel(/Datenschutzhinweise zur Kenntnis genommen/).check();
  await page.waitForTimeout(1200); // Mindestausfüllzeit (in der Einrichtung auf 1 s gesetzt)
  await page.getByRole("button", { name: "Bewerbung absenden" }).click();
  await expect(page.getByRole("heading", { name: "Vielen Dank für Ihre Bewerbung" })).toBeVisible();
  applicationNumber = (await page.locator(".number strong").innerText()).trim();
  expect(applicationNumber).toMatch(/^BW-\d{4}-\d{6}$/);
  await axe(page, "Eingangsseite");
  expect(problems).toEqual([]);
  await ctx.close();

  // Eingangsbestätigung über den simulierten Mailserver (Mailpit)
  // sowie die interne Benachrichtigung der zuständigen Personalabteilung (AT-08)
  const recipients = async () =>
    (await mailpitMessages())
      .filter((m) => m.Subject.includes(applicationNumber))
      .map((m) => m.To[0]!.Address)
      .sort();
  await expect
    .poll(recipients, { timeout: 60_000 })
    .toEqual(["frieda.fiktiva@example.org", "paula.personaltest@example.org"]);
});

test("Personalabteilung: Aufgabe, Benachrichtigung, geprüfte Unterlage, Dokumentschutz und manuelle Erfassung (AT-06, AT-08, AT-44)", async ({ page }) => {
  test.setTimeout(120_000); // Virenprüfung im Hintergrund
  const problems = watchProblems(page);
  await login(page, HR_USER, `${HR_PW}-neu`);
  await expect(page.getByRole("heading", { name: /Willkommen, Paula/ })).toBeVisible();
  await expect(page.getByRole("heading", { name: /Offene Aufgaben/ })).toBeVisible();
  await expect(page.getByRole("link", { name: applicationNumber, exact: true })).toBeVisible(); // Aufgabe
  await expect(page.getByRole("heading", { name: /Benachrichtigungen \(1 neu\)/ })).toBeVisible();
  await expect(page.getByRole("link", { name: new RegExp(`Neue Bewerbung ${applicationNumber}`) })).toBeVisible();
  await axe(page, "Startseite Personalabteilung");

  // Glocke in der Kopfzeile zeigt die neue Benachrichtigung
  const bell = page.getByRole("banner").getByRole("button", { name: "Benachrichtigungen, 1 neu" });
  await bell.click();
  await expect(page.getByRole("region", { name: "Benachrichtigungen", exact: true }).getByRole("link", { name: /Neue Bewerbung/ })).toBeVisible();
  await axe(page, "Benachrichtigungen in der Kopfzeile");
  await bell.click();

  const nav = page.getByRole("navigation", { name: "Hauptnavigation" });
  await nav.getByRole("button", { name: "Bewerbungen" }).click();
  await nav.getByRole("link", { name: "Alle Bewerbungen" }).click();
  await expect(page.getByRole("heading", { name: "Bewerbungen", exact: true })).toBeVisible();
  await page.getByRole("link", { name: applicationNumber, exact: true }).click();
  await expect(page.getByRole("heading", { name: "Frieda Fiktiva" })).toBeVisible();
  await expect(page.getByText("Onlineportal")).toBeVisible();

  // Virenprüfung durch ClamAV im Hintergrund; erst danach ist die Datei abrufbar
  await expect
    .poll(
      async () => {
        await page.reload();
        await expect(page.getByRole("heading", { name: "Unterlagen" })).toBeVisible();
        return page.getByRole("link", { name: "Lebenslauf_Fiktiva.pdf" }).count();
      },
      { timeout: 90_000, intervals: [2_000] },
    )
    .toBe(1);
  const href = await page.getByRole("link", { name: "Lebenslauf_Fiktiva.pdf" }).getAttribute("href");
  const doc = await fetchInPage(page, href!);
  expect(doc.status).toBe(200);
  expect(Buffer.from(doc.body, "base64").equals(PDF)).toBe(true);
  // AT-44: dieselbe Dokument-URL ohne Anmeldung
  const anonymous = await page.context().browser()!.newContext();
  const anon = await anonymous.request.get(new URL(href!, BASE).toString());
  expect(anon.status()).toBe(401);
  expect((await anon.body()).includes(Buffer.from("%PDF"))).toBe(false);
  await anonymous.close();
  await expect(page.getByText("An Mailserver übergeben")).toBeVisible();
  await axe(page, "Bewerbungsdetail");

  // Manuelle Erfassung einer schriftlichen Bewerbung (ohne E-Mail-Adresse)
  await nav.getByRole("link", { name: "Bewerbung erfassen" }).click();
  const option = page.getByLabel("Stelle", { exact: true }).locator("option", { hasText: JOB_TITLE });
  await page.getByLabel("Stelle", { exact: true }).selectOption((await option.getAttribute("value"))!);
  await page.getByLabel("Vorname", { exact: true }).fill("Bruno");
  await page.getByLabel("Nachname", { exact: true }).fill("Briefpost");
  await page.getByRole("button", { name: "Bewerbung erfassen" }).click();
  await expect(page.getByRole("heading", { name: "Bruno Briefpost" })).toBeVisible();
  await expect(page.getByText("Post", { exact: true })).toBeVisible();
  await expect(page.getByText(/BW-\d{4}-\d{6}/).first()).toBeVisible();
  expect(problems).toEqual([]);
});

/** Drückt Tab, bis das fokussierte Element passt; prüft dabei, dass jeder Fokus sichtbar ist. */
async function tabTo(page: Page, matches: (el: { tag: string; text: string; label: string }) => boolean) {
  for (let i = 0; i < 80; i++) {
    await page.keyboard.press("Tab");
    const el = await page.evaluate(() => {
      const a = document.activeElement as HTMLElement | null;
      if (!a || a === document.body) return null;
      const style = getComputedStyle(a);
      const id = a.getAttribute("id");
      const label = (id && document.querySelector(`label[for="${id}"]`)?.textContent) || a.getAttribute("aria-label") || "";
      if (a.tabIndex < 0) return null; // nur programmatisch fokussierbar (z. B. Hauptbereich nach Seitenwechsel)
      return {
        tag: a.tagName.toLowerCase(),
        text: (a.textContent ?? "").trim(),
        label: label.trim(),
        visibleFocus: (style.outlineStyle !== "none" && parseFloat(style.outlineWidth) > 0) || style.boxShadow !== "none",
      };
    });
    if (!el) continue;
    expect(el.visibleFocus, `Fokus nicht sichtbar: ${el.tag} „${el.label || el.text}“`).toBe(true);
    if (matches(el)) return;
  }
  throw new Error("Element per Tastatur nicht erreichbar");
}

test("Initiativbewerbung vollständig per Tastatur mit sichtbarem Fokus (AT-41)", async ({ page }) => {
  // Dateidialog-Abfang vorab aktivieren: Sonst kann der Tastendruck den Dialog öffnen, bevor
  // Playwright ihn abfängt, und das Ereignis geht verloren (zeitabhängiger Fehlschlag).
  const choosers: FileChooser[] = [];
  page.on("filechooser", (c) => choosers.push(c));
  await page.goto("/karriere/");
  await expect(page.getByRole("link", { name: "Initiativ bewerben" })).toBeVisible();
  await tabTo(page, (e) => e.tag === "a" && e.text === "Initiativ bewerben");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Initiativ");
  await expect(page.getByLabel("Vorname *")).toBeVisible();
  const type = async (label: string, value: string) => {
    await tabTo(page, (e) => e.label === label);
    await page.keyboard.type(value);
  };
  await type("Vorname *", "Kira");
  await type("Nachname *", "Klaviatur");
  await type("E-Mail-Adresse *", "kira.klaviatur@example.org");
  await tabTo(page, (e) => e.tag === "button" && e.text.startsWith("Datei auswählen"));
  await page.keyboard.press("Enter");
  await expect.poll(() => choosers.length).toBe(1);
  await choosers[0].setFiles({ name: "Lebenslauf_Klaviatur.pdf", mimeType: "application/pdf", buffer: PDF });
  await expect(page.getByText("Lebenslauf_Klaviatur.pdf")).toBeVisible();
  await tabTo(page, (e) => e.label.startsWith("Ich habe die Datenschutzhinweise"));
  await page.keyboard.press("Space");
  await page.waitForTimeout(1200);
  await tabTo(page, (e) => e.tag === "button" && e.text === "Bewerbung absenden");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { name: "Vielen Dank für Ihre Bewerbung" })).toBeFocused();
  await expect(page.locator(".number strong")).toHaveText(/^BW-\d{4}-\d{6}$/);
});
