import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

// Phase 4: Kommunikation. Läuft nach phase3.spec.ts gegen denselben frischen Stack und setzt die dort
// eingeladene Bewerbung fort (Mailpit als simulierter Mailserver). Alle Daten sind fiktiv.
//
// Gespräch dokumentieren, Zusage und Einstellung (T17, T19–T22) setzen einen bereits begonnenen
// Termin voraus; neue Termine müssen in der Zukunft liegen. Diese Schritte prüfen die API-Tests
// (backend/tests/api/test_phase4.py), nicht dieser Browserlauf.

const BASE = process.env.E2E_BASE_URL ?? "http://127.0.0.1:8480";
const ORIGIN = new URL(BASE).origin;
const MAILPIT = process.env.E2E_MAILPIT_URL ?? "http://127.0.0.1:18025";
const HR_USER = "e2e.personal";
const HR_PW = "Personal-Passwort-E2E-2026-neu";

test.describe.configure({ mode: "serial" });
let appId = "";
let appNumber = "";
let applicantEmail = "";

interface MailSummary {
  ID: string;
  Subject: string;
  To: { Address: string }[];
  Attachments: number;
}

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

async function login(page: Page) {
  await page.goto("/app/");
  await page.getByRole("button", { name: "Lokales Konto" }).click();
  await page.getByLabel("Benutzername").fill(HR_USER);
  // Die Anmeldebremse des Proxys (10 je Minute und IP) greift in der schnellen Testfolge gewollt;
  // nach einer 429-Antwort leert die Oberfläche das Passwortfeld.
  for (let attempt = 0; attempt < 8; attempt++) {
    await page.getByLabel("Passwort", { exact: true }).fill(HR_PW);
    const response = page.waitForResponse((r) =>
      r.url().endsWith("/auth/login"),
    );
    await page.getByRole("button", { name: "Anmelden" }).click();
    if ((await response).status() !== 429) {
      await expect(
        page.getByRole("heading", { name: /Willkommen, Paula/ }),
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

async function mails(): Promise<MailSummary[]> {
  const res = await fetch(`${MAILPIT}/api/v1/messages?limit=200`);
  return ((await res.json()) as { messages: MailSummary[] }).messages;
}

async function calendarPart(id: string): Promise<string> {
  const detail = (await (
    await fetch(`${MAILPIT}/api/v1/message/${id}`)
  ).json()) as {
    Attachments: { PartID: string; ContentType: string }[];
  };
  const part = detail.Attachments.find((a) =>
    a.ContentType.startsWith("text/calendar"),
  );
  expect(part, "Kalenderdatei fehlt").toBeTruthy();
  return (
    await fetch(`${MAILPIT}/api/v1/message/${id}/part/${part!.PartID}`)
  ).text();
}

const mailsTo = async (to: string, subjectStart = "") =>
  (await mails()).filter(
    (m) =>
      m.Subject.startsWith(subjectStart) && m.To.some((t) => t.Address === to),
  );

/** Wartet, bis mehr als `before` passende Nachrichten vorliegen; liefert die neueste. */
async function waitForMail(
  subjectStart: string,
  to: string,
  before = 0,
): Promise<MailSummary> {
  let found: MailSummary | undefined;
  await expect(async () => {
    const list = await mailsTo(to, subjectStart);
    expect(list.length).toBeGreaterThan(before);
    found = list[0];
  }).toPass({ timeout: 90_000, intervals: [2000] });
  return found!;
}

test("Einladung enthält Kalenderdatei; Akte zeigt das Gespräch (VG-01, AT-16, Simulation)", async ({
  page,
}) => {
  const problems = watchProblems(page);
  await login(page);
  const list = await call<{ id: string; number: string }[]>(
    page,
    "GET",
    "/applications?status=eingeladen",
  );
  expect(list.data.length).toBeGreaterThan(0);
  appId = list.data[0]!.id;
  appNumber = list.data[0]!.number;
  const detail = await call<{ email: string }>(
    page,
    "GET",
    `/applications/${appId}`,
  );
  applicantEmail = detail.data.email;

  const invitation = await waitForMail(
    "Einladung zum Vorstellungsgespräch",
    applicantEmail,
  );
  const ics = await calendarPart(invitation.ID);
  expect(ics).toContain("METHOD:REQUEST");
  expect(ics).toContain("SEQUENCE:0");
  expect(ics).toMatch(/UID:[0-9a-f-]+@vamireo-recruiting/);

  await page.goto(`/app/bewerbungen/${appId}`);
  const panel = page.getByRole("region", { name: "Gespräche" });
  await expect(panel.getByText("Musterweg 1, Besprechungsraum")).toBeVisible();
  await expect(panel.getByText("Geplant", { exact: true })).toBeVisible();
  const comm = page.getByRole("region", { name: /E-Mails an die Bewerberin/ });
  await expect(comm.getByText("mit Kalenderdatei")).toBeVisible();
  await axe(page, "Akte mit Gespräch");
  expect(problems).toEqual([]);
});

test("Termin verschieben mit interner Teilnehmerin; aktualisierte Kalenderdatei (VG-01, OE-32, Simulation)", async ({
  page,
}) => {
  test.setTimeout(150_000);
  const problems = watchProblems(page);
  await login(page);
  const applicantBefore = (await mailsTo(applicantEmail)).length;
  const internalBefore = (await mailsTo("fritz.fachtest@example.org")).length;
  await page.goto(`/app/bewerbungen/${appId}`);
  await page.getByRole("button", { name: "Termin verschieben" }).click();
  const dlg = page.getByRole("dialog", { name: "Termin verschieben" });
  const later = new Date(Date.now() + 21 * 24 * 3600 * 1000);
  await dlg
    .getByLabel("Beginn")
    .fill(`${later.toISOString().slice(0, 10)}T14:30`);
  await dlg
    .getByLabel("Link zur Videokonferenz (optional)")
    .fill("https://video.example.invalid/raum-7");
  await dlg.getByRole("checkbox", { name: /Fritz Fachtest/ }).check();
  await expect(
    dlg.getByRole("button", { name: "Verschieben und senden" }),
  ).toBeDisabled();
  await dlg.getByRole("button", { name: "Vorschau erzeugen" }).click();
  await expect(dlg.getByLabel("Text")).toHaveValue(/14:30/);
  await expect(dlg.getByLabel("Text")).toHaveValue(/raum-7/);
  await axe(page, "Termin verschieben");
  await dlg.getByRole("button", { name: "Verschieben und senden" }).click();
  await expect(dlg).toBeHidden();

  const panel = page.getByRole("region", { name: "Gespräche" });
  await expect(panel.getByText("Fritz Fachtest")).toBeVisible();
  await expect(
    panel.getByRole("link", { name: "https://video.example.invalid/raum-7" }),
  ).toBeVisible();

  const moved = await waitForMail("", applicantEmail, applicantBefore);
  expect(moved.Subject).not.toMatch(/^Einladung/);
  const ics = await calendarPart(moved.ID);
  expect(ics).toContain("SEQUENCE:1");
  expect(ics).toContain("raum-7");
  // interne Teilnehmerin: eigene Kalenderdatei ohne Namen der Bewerberin bzw. des Bewerbers
  const internal = await waitForMail(
    "",
    "fritz.fachtest@example.org",
    internalBefore,
  );
  const internalIcs = await calendarPart(internal.ID);
  expect(internalIcs).toContain(appNumber);
  expect(internalIcs).toContain("UID:intern-");

  await page.goto("/app/kalender");
  const berlinMonth = (d: Date) =>
    new Intl.DateTimeFormat("sv-SE", {
      timeZone: "Europe/Berlin",
      year: "numeric",
      month: "2-digit",
    }).format(d);
  const [y0, m0] = berlinMonth(new Date()).split("-").map(Number);
  const [y1, m1] = berlinMonth(later).split("-").map(Number);
  for (let i = 0; i < (y1! - y0!) * 12 + (m1! - m0!); i++) {
    await page.getByRole("button", { name: "Folgemonat →" }).click();
  }
  await expect(
    page.getByRole("link", {
      name: new RegExp(`${appNumber}: 14:30 Uhr Gespräch`),
    }),
  ).toBeVisible();
  await axe(page, "Kalender mit Gespräch");
  expect(problems).toEqual([]);
});

test("Zwischenbescheid mit Vorschau senden und erneut senden (P4-03, Simulation)", async ({
  page,
}) => {
  test.setTimeout(150_000);
  const problems = watchProblems(page);
  await login(page);
  await page.goto(`/app/bewerbungen/${appId}`);
  const comm = page.getByRole("region", { name: /E-Mails an die Bewerberin/ });
  await comm.getByRole("button", { name: "Nachricht senden" }).click();
  const dlg = page.getByRole("dialog", { name: "Nachricht senden" });
  await expect(dlg.getByLabel("Vorlage")).toHaveValue("zwischenbescheid");
  await dlg.getByRole("button", { name: "Vorschau erzeugen" }).click();
  await dlg
    .getByLabel("Betreff")
    .fill("Zwischenstand zu Ihrer Bewerbung (E2E)");
  await axe(page, "Nachricht senden");
  await dlg.getByRole("button", { name: "Senden" }).click();
  await expect(dlg).toBeHidden();
  await waitForMail("Zwischenstand zu Ihrer Bewerbung (E2E)", applicantEmail);

  await expect(async () => {
    await page.reload();
    await expect(
      comm
        .locator("li", { hasText: "Zwischenstand zu Ihrer Bewerbung (E2E)" })
        .getByText("An Mailserver übergeben"),
    ).toBeVisible({ timeout: 1000 });
  }).toPass({ timeout: 60_000, intervals: [2000] });
  const item = comm
    .locator("li", { hasText: "Zwischenstand zu Ihrer Bewerbung (E2E)" })
    .first();
  await item.getByText("Text anzeigen").click();
  page.once("dialog", (d) => void d.accept());
  await item.getByRole("button", { name: "Erneut senden" }).click();
  await expect(comm.getByText("erneut gesendet")).toBeVisible();
  await waitForMail(
    "Zwischenstand zu Ihrer Bewerbung (E2E)",
    applicantEmail,
    1,
  );
  await axe(page, "Kommunikationsverlauf");
  expect(problems).toEqual([]);
});

test("sys: Vorlagenvorschau mit Beispieldaten (P4-01)", async ({ page }) => {
  const problems = watchProblems(page);
  await login(page);
  await page.goto("/app/admin/vorlagen");
  const form = page.locator("form", {
    has: page.getByRole("heading", { name: "Zusage", exact: true }),
  });
  await form
    .getByRole("button", { name: "Vorschau mit Beispieldaten" })
    .click();
  await expect(form.getByText(/Musterfrau/).first()).toBeVisible();
  await axe(page, "Vorlagen mit Vorschau");
  expect(problems).toEqual([]);
});

test("Termin absagen: zurück in die Prüfung, Absage mit Kalenderdatei (METHOD:CANCEL, Simulation)", async ({
  page,
}) => {
  test.setTimeout(150_000);
  const problems = watchProblems(page);
  await login(page);
  await page.goto(`/app/bewerbungen/${appId}`);
  await page.getByRole("button", { name: "Termin absagen" }).click();
  const dlg = page.getByRole("dialog", { name: "Termin absagen" });
  await dlg.getByLabel("Begründung (intern)").fill("Terminkollision (fiktiv)");
  await dlg.getByRole("button", { name: "Vorschau erzeugen" }).click();
  await expect(dlg.getByLabel("Betreff")).not.toHaveValue("");
  await axe(page, "Termin absagen");
  await dlg.getByRole("button", { name: "Senden" }).click();
  await expect(dlg).toBeHidden();
  await expect(page.locator(".page-head .badge")).toHaveText("In Prüfung");
  await expect(
    page
      .getByRole("region", { name: "Gespräche" })
      .locator(".badge", { hasText: /^Abgesagt$/ }),
  ).toBeVisible();

  let cancelIcs = "";
  await expect(async () => {
    for (const m of (await mails()).filter((x) =>
      x.To.some((t) => t.Address === applicantEmail),
    )) {
      if (m.Attachments > 0) {
        const ics = await calendarPart(m.ID);
        if (ics.includes("METHOD:CANCEL")) {
          cancelIcs = ics;
          return;
        }
      }
    }
    throw new Error("Absage noch nicht übergeben");
  }).toPass({ timeout: 90_000, intervals: [2000] });
  expect(cancelIcs).toContain("STATUS:CANCELLED");
  expect(problems).toEqual([]);
});
