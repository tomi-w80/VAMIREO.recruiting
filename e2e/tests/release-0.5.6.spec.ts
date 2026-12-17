import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

// Version 0.5.6: Rubrik „Bundesfreiwilligendienst“ mit Hinweis auf die externe Stelle (Versand gesperrt,
// solange der Platzhalter in der Vorlage steht) und Signaturen der Ansprechpartner mit Vorbelegung des
// öffentlichen Kontakts einer Stelle. Läuft nach den übrigen Tests gegen denselben Stack. Alle Daten
// sind fiktiv.

const HR_USER = "e2e.personal";
const HR_PW = "Personal-Passwort-E2E-2026-neu";
const BASE = process.env.E2E_BASE_URL ?? "http://127.0.0.1:8480";
const ORIGIN = new URL(BASE).origin;
const SIGNATURE =
  "Paula Personaltest (fiktiv)\nPersonalabteilung\nTel. 0000 000000";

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

async function hrLogin(page: Page) {
  await page.goto("/app/");
  await page.getByRole("button", { name: "Lokales Konto" }).click();
  await page.getByLabel("Benutzername").fill(HR_USER);
  // Anmeldebremse von nginx (10/min je IP): bei 429 kurz warten und erneut anmelden
  for (let attempt = 0; attempt < 8; attempt++) {
    await page.getByLabel("Passwort", { exact: true }).fill(HR_PW);
    const response = page.waitForResponse((r) =>
      r.url().endsWith("/auth/login"),
    );
    await page.getByRole("button", { name: "Anmelden" }).click();
    if ((await response).status() !== 429) break;
    await page.waitForTimeout(8_000);
  }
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

test("Signatur pflegen und bei „Neue Stelle“ als öffentlichen Kontakt übernehmen", async ({
  page,
}) => {
  test.setTimeout(120_000);
  const problems = watchProblems(page);
  await hrLogin(page);
  const nav = page.getByRole("navigation", { name: "Hauptnavigation" });
  await nav.getByRole("button", { name: "Stellen" }).click();
  await nav.getByRole("link", { name: "Signaturen" }).click();
  await expect(
    page.getByRole("heading", { name: "Signaturen der Ansprechpartner" }),
  ).toBeVisible();
  await page.getByLabel("Person suchen").fill("Paula");
  await page
    .getByRole("button", { name: /Signatur von .*Paula.* bearbeiten/ })
    .click();
  await page.getByLabel("Signatur", { exact: true }).fill(SIGNATURE);
  await axe(page, "Signaturen");
  await page.getByRole("button", { name: "Speichern" }).click();
  await expect(page.getByText("Tel. 0000 000000")).toBeVisible();

  await nav.getByRole("link", { name: "Neue Stelle" }).click();
  const contact = page.getByLabel("Ansprechpartner (intern)");
  const option = contact.locator("option", { hasText: "Paula" });
  await contact.selectOption({ value: (await option.getAttribute("value"))! });
  await expect(page.getByLabel("Öffentlich angezeigter Kontakt")).toHaveValue(
    SIGNATURE,
  );
  // Der Text bleibt änderbar; von Hand geänderter Text wird nicht überschrieben
  await page
    .getByLabel("Öffentlich angezeigter Kontakt")
    .fill("Bewerbungsteam (fiktiv)");
  await expect(
    page.getByRole("button", { name: /Signatur von .*Paula.* übernehmen/ }),
  ).toBeVisible();
  await axe(page, "Neue Stelle mit Signatur");
  expect(problems).toEqual([]);
});

test("Bundesfreiwilligendienst: Rubrik setzen, filtern, Hinweis-Vorlage gesperrt bis vervollständigt", async ({
  page,
}) => {
  test.setTimeout(150_000);
  const problems = watchProblems(page);
  await hrLogin(page);
  // offene, lesbare Bewerbung mit E-Mail-Adresse, an die Nachrichten gesendet werden dürfen
  const app = (await page.evaluate(async () => {
    const list = (await (
      await fetch("/api/internal/v1/applications?include_closed=false")
    ).json()) as {
      id: string;
      number: string;
      applicant_name: string | null;
    }[];
    for (const a of list.filter((x) => x.applicant_name)) {
      const d = await (
        await fetch(`/api/internal/v1/applications/${a.id}`)
      ).json();
      if (d.can_send_messages && d.workflow?.can_edit) return a;
    }
    return null;
  })) as { id: string; number: string } | null;
  expect(
    app,
    "eine offene Bewerbung mit E-Mail-Adresse aus den vorherigen Tests",
  ).toBeTruthy();
  await page.goto(`/app/bewerbungen/${app!.id}`);
  await page.getByRole("button", { name: "Angaben korrigieren" }).click();
  const edit = page.getByRole("dialog", { name: "Angaben korrigieren" });
  await edit.getByLabel("Rubrik").selectOption("bfd");
  await edit
    .getByLabel("Grund der Korrektur")
    .fill("Bewerbung für den Bundesfreiwilligendienst (E2E)");
  await axe(page, "Angaben korrigieren mit Rubrik");
  await edit.getByRole("button", { name: "Speichern" }).click();
  await expect(edit).toBeHidden();
  await expect(
    page.locator(".page-head .badge", { hasText: "Bundesfreiwilligendienst" }),
  ).toBeVisible();

  const comm = page.getByRole("region", { name: /E-Mails an die Bewerberin/ });
  await comm.getByRole("button", { name: "Nachricht senden" }).click();
  const dlg = page.getByRole("dialog", { name: "Nachricht senden" });
  await dlg.getByLabel("Vorlage").selectOption("bfd_externe_stelle");
  await dlg.getByRole("button", { name: "Vorschau erzeugen" }).click();
  await expect(
    dlg.getByText(/Vorlage ist noch nicht vervollständigt/),
  ).toBeVisible();
  await axe(page, "Hinweis auf die externe Stelle");
  await dlg.getByRole("button", { name: "Senden" }).click();
  await expect(
    dlg.getByText(/Platzhalter für die Kontaktdaten der externen Stelle/),
  ).toBeVisible();
  await dlg.getByRole("button", { name: "Abbrechen" }).click();

  await page.goto("/app/bewerbungen?rubric=bfd");
  await expect(page.getByLabel("Rubrik")).toHaveValue("bfd");
  await expect(page.getByRole("link", { name: app!.number })).toBeVisible();
  await axe(page, "Bewerbungsliste mit Rubrikfilter");
  expect(problems).toEqual([]);
});
