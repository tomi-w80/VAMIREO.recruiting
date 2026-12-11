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
  const input = useRef<HTMLInputElement>(null);
  const { confirm, element } = useConfirm();
  const [msg, setMsg] = useState<string | null>(null);
  const [stamp, setStamp] = useState(() => Date.now());
  const upload = useAction(
    (file: File) => {
      const fd = new FormData();
      fd.append("file", file);
      return api.put<{ message: string }>("/admin/settings/portal-logo", fd);
    },
    [["settings"]],
  );
  const reset = useAction(() => api.del<{ message: string }>("/admin/settings/portal-logo"), [["settings"]]);
  return (
    <section className="card" aria-labelledby="portal-logo-head">
      {element}
      <h2 id="portal-logo-head">Logo des Karriereportals</h2>
      <p className="muted">
        Das Karriereportal zeigt standardmäßig das Logo der Anwendung. Hier können Sie stattdessen ein Logo
        nur für das Portal hinterlegen, etwa das Logo Ihrer Gesellschaft (PNG, JPG oder WEBP, höchstens 1 MB).
        Die Anwendung selbst behält ihr Logo.
      </p>
      {msg && <Alert kind="ok">{msg}</Alert>}
      <ErrorAlert error={upload.error ?? reset.error} />
      <p>{custom ? "Ein eigenes Portal-Logo ist hinterlegt." : "Kein eigenes Portal-Logo hinterlegt."}</p>
      {custom && (
        <p>
          <img
            className="portal-logo-preview"
            src={`/api/public/v1/portal/logo?t=${stamp}`}
            alt="Aktuelles Logo des Karriereportals"
          />
        </p>
      )}
      <div className="row">
        <input
          ref={input}
          type="file"
          accept="image/png,image/jpeg,image/webp"
          className="sr-only"
          id="portal-logo-file"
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
        <label htmlFor="portal-logo-file" className="btn">
          Portal-Logo hochladen
        </label>
        {custom && (
          <button
            className="btn danger"
            type="button"
            disabled={reset.isPending}
            onClick={async () => {
              if (!(await confirm("Das eigene Logo des Karriereportals entfernen?"))) return;
              const r = await reset.mutateAsync(undefined).catch(() => null);
              if (r) setMsg(r.message);
            }}
          >
            Portal-Logo entfernen
          </button>
        )}
      </div>
    </section>
  );
}
