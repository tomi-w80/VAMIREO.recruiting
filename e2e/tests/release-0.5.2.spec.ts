import { existsSync, readFileSync } from "node:fs";
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

// Version 0.5.2: E-Mail-Eingang. Das Bewerbungspostfach ist der IMAP-Testserver `test-imap`
// (compose.test.yaml) mit zwei fiktiven Nachrichten – eine Simulation, kein Kopano. Läuft nach den
// übrigen Tests gegen denselben Stack.

const ADMIN = process.env.E2E_ADMIN_USER ?? "admin";
const ADMIN_PW = process.env.E2E_ADMIN_PASSWORD ?? "";
const BASE = process.env.E2E_BASE_URL ?? "http://127.0.0.1:8480";
const ORIGIN = new URL(BASE).origin;
const STATE_FILE = new URL("../.state/admin.json", import.meta.url);
const TEST_CA = new URL("../../deploy/test-ad/certs/ca.crt", import.meta.url);
const HR_USER = "e2e.personal";
const HR_PW = "Personal-Passwort-E2E-2026-neu";
const SUBJECT = "Bewerbung als E2E-Fachkraft Wohnen (m/w/d)";
const AD_SUBJECT = "Sonderangebot Bürobedarf (fiktiv)";
const CV = "Lebenslauf Tilda Testfrau.pdf";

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

async function submitLogin(page: Page, password: string) {
  // Anmeldebremse von nginx (10/min je IP): bei 429 kurz warten und erneut anmelden
  for (let attempt = 0; attempt < 8; attempt++) {
    await page.getByLabel("Passwort", { exact: true }).fill(password);
    const response = page.waitForResponse((r) =>
      r.url().endsWith("/auth/login"),
    );
    await page.getByRole("button", { name: "Anmelden" }).click();
    if ((await response).status() !== 429) return;
    await page.waitForTimeout(8_000);
  }
  throw new Error("Anmeldung wiederholt durch die Anmeldebremse abgewiesen");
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
  await submitLogin(page, ADMIN_PW);
  await page.getByLabel("Code").fill(state.recovery[4]!);
  await page.getByRole("button", { name: "Bestätigen" }).click();
  await expect(page.getByRole("heading", { name: /Willkommen/ })).toBeVisible();
}

async function hrLogin(page: Page) {
  await page.goto("/app/");
  await page.getByRole("button", { name: "Lokales Konto" }).click();
  await page.getByLabel("Benutzername").fill(HR_USER);
  await submitLogin(page, HR_PW);
  await expect(page.getByRole("heading", { name: /Willkommen/ })).toBeVisible();
}

async function call<T = unknown>(page: Page, method: string, path: string) {
  return page.evaluate(
    async ([m, p]) => {
      const me = await (await fetch("/api/internal/v1/auth/me")).json();
      const res = await fetch(`/api/internal/v1${p}`, {
        method: m as string,
        headers: { "X-CSRF-Token": me.csrf_token },
      });
      return {
        status: res.status,
        data: (await res.json().catch(() => null)) as unknown,
      };
    },
    [method, path] as const,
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

test("sys → E-Mail-Eingang: Postfach einrichten, Verbindung testen, abrufen (Simulation)", async ({
  page,
}) => {
  test.setTimeout(120_000);
  const problems = watchProblems(page);
  await adminLogin(page);
  await page.goto("/app/admin/e-mail-eingang");
  await expect(
    page.getByRole("heading", { name: "E-Mail-Eingang", level: 1 }),
  ).toBeVisible();
  await page.getByLabel("Server", { exact: true }).fill("test-imap");
  await page.getByLabel("Port", { exact: true }).fill("1993");
  await page.getByLabel("Benutzername").fill("bewerbung");
  await page
    .getByLabel("Passwort", { exact: true })
    .fill("Imap-Testpasswort-3");
  await page
    .getByLabel("Eigene Zertifizierungsstelle (PEM, optional)")
    .fill(readFileSync(TEST_CA, "utf8"));
  await page.getByLabel("Bewerbungspostfach abrufen").check();
  await axe(page, "Postfach-Einstellungen");
  await page.getByRole("button", { name: "Speichern" }).click();
  await expect(page.getByText("Gespeichert.")).toBeVisible();
  await expect(page.getByLabel("Passwort", { exact: true })).toHaveValue("");
  await expect(
    page.getByText("Ein Passwort ist gespeichert.", { exact: false }),
  ).toBeVisible();

  await page.getByRole("button", { name: "Verbindung testen" }).click();
  await expect(
    page.getByText(/^Verbindung erfolgreich\. Im Ordner „INBOX“ liegen/),
  ).toBeVisible();
  await page.getByRole("button", { name: "Jetzt abrufen" }).click();
  await expect(
    page.getByText("Der Abruf wurde angestoßen.", { exact: false }),
  ).toBeVisible();
  await expect
    .poll(
      async () =>
        (await call<{ open_count: number }>(page, "GET", "/admin/mail-intake"))
          .data.open_count,
      {
        timeout: 60_000,
      },
    )
    .toBe(2);
  // Die Administration sieht keine Nachrichten (keine fachlichen Rechte, CLAUDE.md Regel 5)
  expect((await call(page, "GET", "/mail-intake")).status).toBe(403);
  await page.reload();
  await expect(
    page.getByText(/Abruf erfolgreich: 2 neue Nachrichten/).first(),
  ).toBeVisible();
  await axe(page, "Postfach-Status");
  expect(problems).toEqual([]);
});

test("E-Mail-Eingang: Bewerbung per Klick übernehmen, Werbung verwerfen (BW-04, Simulation)", async ({
  page,
}) => {
  test.setTimeout(180_000);
  const problems = watchProblems(page);
  await hrLogin(page);
  await expect(
    page.getByRole("link", { name: /2 Nachrichten warten im E-Mail-Eingang/ }),
  ).toBeVisible();
  const nav = page.getByRole("navigation", { name: "Hauptnavigation" });
  await nav.getByRole("button", { name: "Bewerbungen" }).click();
  await nav.getByRole("link", { name: "E-Mail-Eingang" }).click();
  await expect(
    page.getByRole("heading", { name: "E-Mail-Eingang", level: 1 }),
  ).toBeVisible();
  await expect(page.getByRole("link", { name: "Offen (2)" })).toBeVisible();
  await axe(page, "E-Mail-Eingang");

  await page.getByRole("link", { name: SUBJECT }).click();
  await expect(
    page.getByRole("heading", { name: SUBJECT, level: 1 }),
  ).toBeVisible();
  await expect(
    page.getByText("anbei sende ich Ihnen meine Bewerbung"),
  ).toBeVisible();
  await expect(
    page.getByText(/Fotos\.zip: Zulässig sind PDF, DOCX, JPG und PNG/),
  ).toBeVisible();
  // Virenprüfung abwarten: danach ist der Anhang abrufbar
  await expect(async () => {
    await page.reload();
    await expect(page.getByRole("link", { name: CV })).toBeVisible({
      timeout: 2_000,
    });
  }).toPass({ timeout: 60_000 });
  await axe(page, "Nachricht");

  await page
    .getByRole("link", { name: "Als neue Bewerbung übernehmen" })
    .click();
  await expect(
    page.getByRole("heading", { name: "Bewerbung aus E-Mail übernehmen" }),
  ).toBeVisible();
  await expect(page.getByLabel("Vorname")).toHaveValue("Tilda");
  await expect(page.getByLabel("Nachname")).toHaveValue("Testfrau");
  await expect(page.getByLabel("E-Mail", { exact: true })).toHaveValue(
    "tilda.testfrau@example.org",
  );
  await expect(page.getByLabel("Eingangsweg")).toHaveValue("email");
  await expect(
    page.getByRole("checkbox", { name: new RegExp(CV.replace(/\./g, "\\.")) }),
  ).toBeChecked();
  await expect(page.getByLabel(`Art der Unterlage: ${CV}`)).toHaveValue(
    "lebenslauf",
  );
  const job = page.getByLabel("Stelle", { exact: true });
  const value = await job
    .locator("option", { hasText: "E2E-Teststelle" })
    .first()
    .getAttribute("value");
  await job.selectOption(value!);
  await axe(page, "Übernahme");
  await page.getByRole("button", { name: "Bewerbung erfassen" }).click();
  await expect(page).toHaveURL(/\/app\/bewerbungen\/[0-9a-f-]{36}$/);
  await expect(
    page.getByRole("heading", { name: /Tilda Testfrau/ }),
  ).toBeVisible();
  await expect(page.getByRole("link", { name: CV })).toBeVisible();

  await page.goto("/app/e-mail-eingang");
  await expect(page.getByRole("link", { name: "Offen (1)" })).toBeVisible();
  await page.getByRole("link", { name: AD_SUBJECT }).click();
  await page.getByLabel("Grund").selectOption("spam");
  await page.getByRole("button", { name: "Nachricht verwerfen" }).click();
  await page
    .getByRole("dialog", { name: "Bitte bestätigen" })
    .getByRole("button", { name: "Bestätigen" })
    .click();
  await expect(page.getByText("Keine offenen Nachrichten.")).toBeVisible();
  await page.getByRole("link", { name: "Verworfen (1)" }).click();
  await expect(
    page.getByRole("cell", { name: /Spam oder Werbung/ }),
  ).toBeVisible();
  await axe(page, "Verworfen");
  expect(problems).toEqual([]);
});
