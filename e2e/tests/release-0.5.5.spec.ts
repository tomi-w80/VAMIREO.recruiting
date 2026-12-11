import { existsSync, readFileSync } from "node:fs";
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";

// Version 0.5.5: Grundausstattung nach „Technische Anforderungen VAMIREO“ – App-Installation
// (Manifest, Service Worker, Offline-Seite), Handbuch durchsuchbar und druckbar, Logos unter
// sys → Organisation, Windows-Anmeldung ohne Einrichtung unsichtbar. Läuft nach den übrigen
// Tests gegen denselben Stack. Alle Daten sind fiktiv.

const ADMIN = process.env.E2E_ADMIN_USER ?? "admin";
const ADMIN_PW = process.env.E2E_ADMIN_PASSWORD ?? "";
const BASE = process.env.E2E_BASE_URL ?? "http://127.0.0.1:8480";
const ORIGIN = new URL(BASE).origin;
const STATE_FILE = new URL("../.state/admin.json", import.meta.url);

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
  await page.getByLabel("Code").fill(state.recovery[5]!);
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

test("App-Installation: Manifest, Symbole, Service Worker und Offline-Seite", async ({
  page,
  request,
}) => {
  const manifest = await request.get("/app/manifest.webmanifest");
  expect(manifest.status()).toBe(200);
  expect(manifest.headers()["content-type"]).toContain(
    "application/manifest+json",
  );
  const data = (await manifest.json()) as {
    start_url: string;
    scope: string;
    display: string;
    icons: { src: string; sizes: string; purpose?: string }[];
  };
  expect(data.start_url).toBe("/app/");
  expect(data.scope).toBe("/app/");
  expect(data.display).toBe("standalone");
  expect(data.icons.map((i) => i.sizes)).toEqual(
    expect.arrayContaining(["192x192", "512x512"]),
  );
  expect(data.icons.some((i) => i.purpose === "maskable")).toBe(true);
  for (const icon of data.icons) {
    const res = await request.get(icon.src);
    expect(res.status(), icon.src).toBe(200);
    expect(res.headers()["content-type"]).toContain("image/png");
  }

  const sw = await request.get("/app/sw.js");
  expect(sw.status()).toBe(200);
  expect(sw.headers()["cache-control"]).toContain("no-cache");
  // Der Service Worker fasst die API nie an (keine Bewerberdaten im Gerätespeicher).
  expect(await sw.text()).toContain('startsWith("/api/")) return;');

  const problems = watchProblems(page);
  await page.goto("/app/");
  await expect(page.locator('link[rel="manifest"]')).toHaveAttribute(
    "href",
    "/app/manifest.webmanifest",
  );
  const registered = await page.evaluate(async () => {
    const reg = await navigator.serviceWorker.ready;
    return reg.scope;
  });
  expect(registered).toBe(`${ORIGIN}/app/`);

  // Offline: Navigation zeigt die Offline-Seite statt eines Browserfehlers.
  await page.context().setOffline(true);
  await page.goto("/app/stellen").catch(() => undefined);
  await expect(
    page.getByRole("heading", { name: /keine Verbindung/i }),
  ).toBeVisible();
  await page.context().setOffline(false);
  expect(
    problems.filter((p) => !p.includes("ERR_INTERNET_DISCONNECTED")),
  ).toEqual([]);
});

test("Windows-Anmeldung ist ohne Einrichtung nicht sichtbar und nicht erreichbar", async ({
  page,
  request,
}) => {
  const branding = await request.get("/api/public/v1/branding");
  expect(
    ((await branding.json()) as { windows_login?: boolean }).windows_login,
  ).toBe(false);
  const res = await request.post("/api/internal/v1/auth/kerberos", {
    headers: { "X-VAMIREO-Login": "1" },
  });
  expect(res.status()).toBe(404);
  await page.goto("/app/");
  await expect(
    page.getByRole("button", { name: "Lokales Konto" }),
  ).toBeVisible();
  await expect(
    page.getByRole("button", { name: /Windows-Anmeldung/ }),
  ).toHaveCount(0);
});

test("Handbuch: Suche über beide Handbücher, Sprung zum Abschnitt, Druckansicht; Logos unter Organisation", async ({
  page,
}) => {
  const problems = watchProblems(page);
  await adminLogin(page);
  await page.goto("/app/admin/handbuch");
  await expect(
    page.getByRole("heading", { name: "Benutzerhandbuch", level: 1 }),
  ).toBeVisible();

  const box = page.getByRole("searchbox", { name: "Im Handbuch suchen" });
  await box.fill("x");
  await expect(
    page.getByText("Bitte mindestens zwei Zeichen eingeben."),
  ).toBeVisible();
  await box.fill("gibtesnichtimhandbuch");
  await expect(page.getByText("Keine Treffer.")).toBeVisible();

  // Begriff aus dem Administrationshandbuch: Treffer führt in das andere Handbuch.
  await box.fill("Windows-Anmeldung keytab");
  const hits = page.getByRole("region", { name: "Suche im Handbuch" });
  await expect(hits.getByText(/Abschnitte? gefunden/)).toBeVisible();
  await expect(hits.locator("mark").first()).toBeVisible();
  await axe(page, "Handbuchsuche mit Treffern");
  await hits
    .getByRole("link", { name: /Windows-Anmeldung/ })
    .first()
    .click();
  await expect(page).toHaveURL(
    /\/admin\/handbuch\/administration#5-1-windows-anmeldung/,
  );
  await expect(
    page.getByRole("heading", { name: "Administrationshandbuch", level: 1 }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: /5\.1 Windows-Anmeldung/ }),
  ).toBeInViewport();

  // Druckansicht: nur der Text, ohne Navigation, Suche und Inhaltsverzeichnis.
  await expect(page.getByRole("button", { name: "Drucken" })).toBeVisible();
  await page.emulateMedia({ media: "print" });
  await expect(page.locator(".sidebar")).toBeHidden();
  await expect(page.locator(".topbar")).toBeHidden();
  await expect(page.getByRole("navigation", { name: "Inhalt" })).toBeHidden();
  await expect(box).toBeHidden();
  await expect(page.getByRole("button", { name: "Drucken" })).toBeHidden();
  await expect(page.getByText(/Stand des Handbuchs entspricht/)).toBeVisible();
  await expect(
    page.getByRole("heading", { name: /5\.1 Windows-Anmeldung/ }),
  ).toBeVisible();
  await page.emulateMedia({ media: "screen" });

  // Logos (Anwendung und Karriereportal) liegen unter sys → Organisation.
  await page.goto("/app/admin/organisation");
  await expect(
    page.getByRole("heading", { name: "Organisation", level: 1 }),
  ).toBeVisible();
  await expect(page.locator("#portal-logo-file")).toBeAttached();
  await expect(
    page.getByRole("heading", { name: "Logo der Anwendung" }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Logo des Karriereportals" }),
  ).toBeVisible();
  await axe(page, "Organisation mit Logos");
  await page.goto("/app/admin/einstellungen");
  await expect(page.locator("#portal-logo-file")).toHaveCount(0);
  expect(problems).toEqual([]);
});
