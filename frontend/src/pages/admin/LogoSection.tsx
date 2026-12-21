import { useQuery } from "@tanstack/react-query";
import { useRef, useState } from "react";
import { api } from "../../api/client";
import { useAction } from "../../api/hooks";
import type { SystemSettings } from "../../api/types";
import { useAuth } from "../../auth/AuthContext";
import { Logo } from "../../components/Logo";
import { Alert, ErrorAlert, useConfirm } from "../../components/ui";

/** Logos unter sys → Organisation (ab 0.5.5; vorher unter Einstellungen). Gleiche Berechtigung wie bisher. */
export function LogoSection() {
  const { can } = useAuth();
  const s = useQuery({
    queryKey: ["settings"],
    queryFn: () => api.get<SystemSettings>("/admin/settings"),
    enabled: can("system.settings.manage"),
  });
  if (!can("system.settings.manage") || !s.data) return null;
  return (
    <>
      <LogoCard custom={s.data.logo_custom} />
      <PortalLogoCard custom={s.data.portal_logo_custom} />
      <PortalSidebarImageCard custom={s.data.portal_sidebar_image_custom} />
    </>
  );
}

function LogoCard({ custom }: { custom: boolean }) {
  const { refresh } = useAuth();
  const input = useRef<HTMLInputElement>(null);
  const { confirm, element } = useConfirm();
  const [msg, setMsg] = useState<string | null>(null);
  const upload = useAction(
    (file: File) => {
      const fd = new FormData();
      fd.append("file", file);
      return api.put("/admin/settings/logo", fd);
    },
    [["settings"]],
  );
  const reset = useAction(() => api.del("/admin/settings/logo"), [["settings"]]);
  const reload = () => {
    void refresh();
    window.location.reload();
  };
  return (
    <section className="card">
      {element}
      <h2>Logo der Anwendung</h2>
      <p className="muted">
        Standardmäßig wird das Original-Logo von VAMIREO.recruiting unverändert angezeigt. Ein eigenes Logo
        (PNG, JPG oder WEBP, höchstens 1 MB) ersetzt es in der gesamten Anwendung.
      </p>
      {msg && <Alert kind="ok">{msg}</Alert>}
      <ErrorAlert error={upload.error ?? reset.error} />
      <div style={{ width: 280, height: 64, marginBottom: 16 }}>
        <Logo />
      </div>
      <div className="row">
        <input
          ref={input}
          type="file"
          accept="image/png,image/jpeg,image/webp"
          className="sr-only"
          id="logo-file"
          onChange={async (e) => {
            const file = e.target.files?.[0];
            if (
              file &&
              (await upload.mutateAsync(file).then(
                () => true,
                () => false,
              ))
            ) {
              setMsg("Logo übernommen.");
              reload();
            }
            e.target.value = "";
          }}
        />
        <label htmlFor="logo-file" className="btn">
          Eigenes Logo hochladen
        </label>
        {custom && (
          <button
            className="btn"
            onClick={async () => {
              if (await confirm("Eigenes Logo entfernen und das Original-Logo verwenden?"))
                if (
                  await reset.mutateAsync(undefined).then(
                    () => true,
                    () => false,
                  )
                )
                  reload();
            }}
          >
            Original-Logo wiederherstellen
          </button>
        )}
      </div>
    </section>
  );
}

/** Eigenes Logo nur für das Karriereportal, z. B. das Logo der Gesellschaft (0.5.1). */
function PortalLogoCard({ custom }: { custom: boolean }) {
  return (
    <PortalImageCard
      custom={custom}
      id="portal-logo"
      endpoint="/admin/settings/portal-logo"
      preview="/api/public/v1/portal/logo"
      title="Logo des Karriereportals"
      noun="Portal-Logo"
      text="Das Karriereportal zeigt standardmäßig das Logo der Anwendung. Hier können Sie stattdessen ein Logo nur für das Portal hinterlegen, etwa das Logo Ihrer Gesellschaft (PNG, JPG oder WEBP, höchstens 1 MB). Die Anwendung selbst behält ihr Logo."
    />
  );
}

/** Bild über der Seitennavigation des Portals, wie auf der Website der Gesellschaft (0.5.7). */
function PortalSidebarImageCard({ custom }: { custom: boolean }) {
  return (
    <PortalImageCard
      custom={custom}
      id="portal-side-image"
      endpoint="/admin/settings/portal-sidebar-image"
      preview="/api/public/v1/portal/sidebar-image"
      title="Bild der Seitennavigation im Karriereportal"
      noun="Bild"
      text="Optional: ein Bild, das im Karriereportal über der linken Seitennavigation steht – etwa das Symbol aus der Seitennavigation Ihrer Website (PNG, JPG oder WEBP, höchstens 1 MB, empfohlen etwa 120 × 120 Pixel). Es ist schmückend und wird Screenreadern nicht vorgelesen."
    />
  );
}

function PortalImageCard({
  custom,
  id,
  endpoint,
  preview,
  title,
  noun,
  text,
}: {
  custom: boolean;
  id: string;
  endpoint: string;
  preview: string;
  title: string;
  noun: string;
  text: string;
}) {
  const input = useRef<HTMLInputElement>(null);
  const { confirm, element } = useConfirm();
  const [msg, setMsg] = useState<string | null>(null);
  const [stamp, setStamp] = useState(() => Date.now());
  const upload = useAction(
    (file: File) => {
      const fd = new FormData();
      fd.append("file", file);
      return api.put<{ message: string }>(endpoint, fd);
    },
    [["settings"]],
  );
  const reset = useAction(() => api.del<{ message: string }>(endpoint), [["settings"]]);
  return (
    <section className="card" aria-labelledby={`${id}-head`}>
      {element}
      <h2 id={`${id}-head`}>{title}</h2>
      <p className="muted">{text}</p>
      {msg && <Alert kind="ok">{msg}</Alert>}
      <ErrorAlert error={upload.error ?? reset.error} />
      <p>{custom ? `Ein eigenes ${noun} ist hinterlegt.` : `Kein eigenes ${noun} hinterlegt.`}</p>
      {custom && (
        <p>
          <img className="portal-logo-preview" src={`${preview}?t=${stamp}`} alt={`Aktuelles ${title}`} />
        </p>
      )}
      <div className="row">
        <input
          ref={input}
          type="file"
          accept="image/png,image/jpeg,image/webp"
          className="sr-only"
          id={`${id}-file`}
          onChange={async (e) => {
            const file = e.target.files?.[0];
            e.target.value = "";
            if (!file) return;
            const r = await upload.mutateAsync(file).catch(() => null);
            if (r) {
              setMsg(r.message);
              setStamp(Date.now());
            }
          }}
        />
        <label htmlFor={`${id}-file`} className="btn">
          {noun} hochladen
        </label>
        {custom && (
          <button
            className="btn danger"
            type="button"
            disabled={reset.isPending}
            onClick={async () => {
              if (!(await confirm(`${noun} des Karriereportals entfernen?`))) return;
              const r = await reset.mutateAsync(undefined).catch(() => null);
              if (r) setMsg(r.message);
            }}
          >
            {noun} entfernen
          </button>
        )}
      </div>
    </section>
  );
}
