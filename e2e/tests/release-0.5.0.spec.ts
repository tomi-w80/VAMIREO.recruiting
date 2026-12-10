import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

// Version 0.5.0 (Phase 5): Bewerberpool mit Einwilligung über den persönlichen Link, Auswertungen,
// Beteiligungsregeln, Löschübersicht, vorzeitige Löschung und Audit-Export. Läuft nach phase1–phase4
// und release-0.3.1 gegen denselben frischen Stack (Mailpit als simulierter Mailserver). Alle Daten
// sind fiktiv.

const BASE = process.env.E2E_BASE_URL ?? "http://127.0.0.1:8480";
const ORIGIN = new URL(BASE).origin;
const MAILPIT = process.env.E2E_MAILPIT_URL ?? "http://127.0.0.1:18025";
const HR_USER = "e2e.personal";
const HR_PW = "Personal-Passwort-E2E-2026-neu";
const DSB_USER = "e2e.datenschutz";
const DSB_PW = "Datenschutz-Passwort-E2E-2026-neu";

test.describe.configure({ mode: "serial" });
let appId = "";
let appNumber = "";
let applicantEmail = "";
let consentPath = "";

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
  // Die Anmeldebremse des Proxys (10 je Minute und IP) greift in der schnellen Testfolge gewollt.
  for (let attempt = 0; attempt < 8; attempt++) {
    await page.getByLabel("Passwort", { exact: true }).fill(password);
    const response = page.waitForResponse((r) =>
      r.url().endsWith("/auth/login"),
    );
    await page.getByRole("button", { name: "Anmelden" }).click();
    if ((await response).status() !== 429) {
      await expect(
        page.getByRole("heading", { name: /Willkommen/ }),
      ).toBeVisible();
      return;
    }
    await expect(
      page.getByText(/Zu viele Anfragen in kurzer Zeit/),
    ).toBeVisible();
    await page.waitForTimeout(8_000);
  }
  throw new Error("Anmeldung wiederholt durch die Anmeldebremse abgewiesen");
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

async function confirmDialog(page: Page) {
  await page
    .getByRole("dialog", { name: "Bitte bestätigen" })
    .getByRole("button", { name: "Bestätigen" })
    .click();
}

test("Rückzug, Einwilligung per Link, Zustimmung im Portal, Aufnahme in den Pool (BP-01, AT-21, Simulation)", async ({
  page,
}) => {
  test.setTimeout(180_000);
  const problems = watchProblems(page);
  await login(page, HR_USER, HR_PW);
  const list = await call<{ id: string; number: string }[]>(
    page,
    "GET",
    "/applications?status=in_pruefung",
  );
  expect(list.data.length).toBeGreaterThan(0);
  appId = list.data[0]!.id;
  appNumber = list.data[0]!.number;
  const detail = await call<{ email: string; version: number }>(
    page,
    "GET",
    `/applications/${appId}`,
  );
  applicantEmail = detail.data.email;
  const today = new Intl.DateTimeFormat("sv-SE", {
    timeZone: "Europe/Berlin",
  }).format(new Date());
  const withdrawn = await call(
    page,
    "POST",
    `/applications/${appId}/transitions/T23`,
    {
      expected_version: detail.data.version,
      occurred_on: today,
      channel: "E-Mail",
    },
  );
  expect(withdrawn.status, JSON.stringify(withdrawn.data)).toBe(200);

  await page.goto(`/app/bewerbungen/${appId}`);
  const dp = page.getByRole("region", { name: "Datenschutz und Löschung" });
  await expect(dp.getByText(/\(Rückzug\)/)).toBeVisible();
  const pool = page.getByRole("region", { name: "Bewerberpool" });
  await pool
    .getByRole("button", { name: "Einwilligung per Link anfordern" })
    .click();
  await confirmDialog(page);
  await expect(pool.getByText("Angefordert").first()).toBeVisible();
  await axe(page, "Akte nach Rückzug mit Pool und Datenschutz");

  // Mail mit persönlichem Link (Mailpit)
  await expect(async () => {
    const res = await fetch(`${MAILPIT}/api/v1/messages?limit=200`);
    const msgs = (
      (await res.json()) as {
        messages: { ID: string; Subject: string; To: { Address: string }[] }[];
      }
    ).messages.filter(
      (m) =>
        m.Subject.includes("Bewerberpool") &&
        m.To.some((t) => t.Address === applicantEmail),
    );
    expect(msgs.length).toBeGreaterThan(0);
    const text = (
      (await (
        await fetch(`${MAILPIT}/api/v1/message/${msgs[0]!.ID}`)
      ).json()) as { Text: string }
    ).Text;
    const match = text.match(/\/karriere\/einwilligung\/[A-Za-z0-9_-]+/);
    expect(match, "Link fehlt in der E-Mail").toBeTruthy();
    consentPath = match![0];
  }).toPass({ timeout: 90_000, intervals: [2000] });

  // Portal: Zustimmung ohne Anmeldung
  const portalContext = await page.context().browser()!.newContext({
    baseURL: BASE,
    locale: "de-DE",
  });
  const portal = await portalContext.newPage();
  const portalProblems = watchProblems(portal);
  await portal.goto(consentPath);
  await expect(
    portal.getByRole("heading", { name: "Einwilligung Bewerberpool" }),
  ).toBeVisible();
  await expect(
    portal.getByRole("button", { name: "Einwilligen", exact: true }),
  ).toBeDisabled();
  await axe(portal, "Portal: Einwilligung");
  await portal.getByLabel("Ich habe den Text gelesen und willige ein.").check();
  await portal
    .getByRole("button", { name: "Einwilligen", exact: true })
    .click();
  await expect(
    portal.getByText(/Ihre Einwilligung ist erteilt und gilt bis/),
  ).toBeVisible();
  expect(portalProblems).toEqual([]);
  await portalContext.close();

  await page.reload();
  await pool.getByRole("button", { name: "In den Pool aufnehmen" }).click();
  const dlg = page.getByRole("dialog", {
    name: "In den Bewerberpool aufnehmen",
  });
  await dlg.getByLabel("Schlagworte").fill("Pflege, Teilzeit");
  await dlg.getByRole("button", { name: "Speichern" }).click();
  await expect(dlg).toBeHidden();
  await expect(pool.getByText("Pflege")).toBeVisible();

  await page.goto("/app/pool");
  await expect(
    page.getByRole("heading", { name: "Bewerberpool" }),
  ).toBeVisible();
  await expect(
    page.getByRole("region", { name: "Bewerberpool" }).getByText(appNumber),
  ).toBeVisible();
  await axe(page, "Bewerberpool");
  expect(problems).toEqual([]);
});

test("Widerruf im Portal beendet den Pool-Eintrag (BP-01)", async ({
  page,
}) => {
  const problems = watchProblems(page);
  await page.goto(`/karriere${consentPath.replace(/^\/karriere/, "")}`);
  await page.getByRole("button", { name: "Einwilligung widerrufen" }).click();
  await expect(
    page.getByText(/Ihre Einwilligung ist widerrufen/),
  ).toBeVisible();
  await axe(page, "Portal: Widerruf");

  await login(page, HR_USER, HR_PW);
  const privacy = await call<{ pool_entry: { status: string } | null }>(
    page,
    "GET",
    `/applications/${appId}/privacy`,
  );
  expect(privacy.data.pool_entry?.status ?? "beendet").not.toBe("aktiv");
  expect(problems).toEqual([]);
});

test("Auswertungen mit Tabellen und Export; Beteiligungsregel anlegen (ST-02, BET-01)", async ({
  page,
}) => {
  const problems = watchProblems(page);
  await login(page, HR_USER, HR_PW);
  await page.goto("/app/auswertungen");
  await expect(
    page.getByRole("heading", { name: "Auswertungen" }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Bewerbungseingang je Monat" }),
  ).toBeVisible();
  await axe(page, "Auswertungen");
  const csv = await page.evaluate(async () => {
    const r = await fetch("/api/internal/v1/stats/export?format=csv");
    return {
      status: r.status,
      type: r.headers.get("content-type"),
      text: await r.text(),
    };
  });
  expect(csv.status).toBe(200);
  expect(csv.type).toContain("text/csv");
  expect(csv.text).not.toContain("@example.org"); // keine Personendaten

  await page.goto("/app/admin/beteiligung");
  await expect(
    page.getByRole("heading", { name: "Beteiligung und Freigaben" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Regel anlegen" }).click();
  const dlg = page.getByRole("dialog", { name: "Regel anlegen" });
  await dlg.getByLabel("Bezeichnung").fill("Anhörung Betriebsrat (E2E)");
  await dlg.getByLabel("Beteiligte Rolle").selectOption({ index: 1 });
  await axe(page, "Beteiligungsregel anlegen");
  await dlg.getByRole("button", { name: "Speichern" }).click();
  await expect(dlg).toBeHidden();
  await expect(
    page
      .getByRole("region", { name: "Beteiligungsregeln" })
      .getByText("Anhörung Betriebsrat (E2E)"),
  ).toBeVisible();
  await axe(page, "Beteiligungsregeln");
  expect(problems).toEqual([]);
});

test("Datenschutz: Fristen, vorzeitige Löschung mit Nachweis, Audit-Export (DS-01, DS-02, SI-02)", async ({
  page,
}) => {
  const problems = watchProblems(page);
  await login(page, DSB_USER, DSB_PW);
  await page.goto("/app/admin/aufbewahrung");
  await expect(
    page.getByRole("heading", { name: "Aufbewahrung und Löschung" }),
  ).toBeVisible();
  const rejection = page.locator("form", {
    has: page.getByRole("heading", { name: "Nach Absage" }),
  });
  await expect(rejection.getByLabel("Frist in Monaten")).toHaveValue("6");
  await expect(rejection.getByLabel("Beschreibung")).toHaveValue(
    /vom Auftraggeber am 10\.12\.2026 bestätigt/,
  );
  await axe(page, "Aufbewahrung und Löschung");

  await page.goto("/app/loeschuebersicht");
  await page.getByLabel("Zeitraum").selectOption("365");
  await page
    .getByRole("button", { name: `Datenschutz zu ${appNumber} öffnen` })
    .click();
  const panel = page
    .getByRole("dialog")
    .getByRole("region", { name: "Datenschutz und Löschung" });
  await panel.getByRole("button", { name: "Vorzeitig löschen" }).click();
  const del = page.getByRole("dialog", { name: "Bewerbung vorzeitig löschen" });
  await del
    .getByLabel("Grund")
    .fill("Löschverlangen der betroffenen Person (fiktiv)");
  await del.getByLabel(/Zur Bestätigung die Bewerbungsnummer/).fill(appNumber);
  await axe(page, "Vorzeitig löschen");
  await del.getByRole("button", { name: "Endgültig löschen" }).click();
  await expect(del).toBeHidden();
  const log = page.getByRole("region", { name: "Löschnachweise" });
  await expect(log.getByText(appNumber)).toBeVisible();
  await expect(
    page.getByRole("button", { name: `Datenschutz zu ${appNumber} öffnen` }),
  ).toBeHidden();
  await axe(page, "Löschübersicht");

  await page.goto("/app/admin/protokoll");
  await expect(page.getByRole("link", { name: "Export CSV" })).toBeVisible();
  const audit = await page.evaluate(async () => {
    const r = await fetch("/api/internal/v1/admin/audit/export");
    return { status: r.status, text: await r.text() };
  });
  expect(audit.status).toBe(200);
  expect(audit.text).toContain("application.deleted");
  await axe(page, "Audit-Protokoll");
  expect(problems).toEqual([]);
});
