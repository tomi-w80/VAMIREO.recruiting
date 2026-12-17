import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { api } from "../../api/client";
import { useAction } from "../../api/hooks";
import type { ContactSignature } from "../../api/types";
import { Alert, ErrorAlert, Field, Loading, TextArea, fieldError } from "../../components/ui";

/**
 * Signaturen der Ansprechpartner (0.5.6). Gepflegt nur von der Personalabteilung (Recht
 * job.contact_signatures). Bei der Auswahl des Ansprechpartners einer Stelle wird die Signatur in
 * „Öffentlich angezeigter Kontakt“ eingesetzt. Gespeicherte Stellen ändern sich dadurch nicht.
 */
export function ContactSignaturesPage() {
  const rows = useQuery({
    queryKey: ["contact-signatures"],
    queryFn: () => api.get<ContactSignature[]>("/contact-signatures"),
  });
  const [filter, setFilter] = useState("");
  const [editing, setEditing] = useState<string | null>(null);
  if (rows.isLoading) return <Loading />;
  const term = filter.trim().toLowerCase();
  const visible = (rows.data ?? []).filter((r) => !term || r.name.toLowerCase().includes(term));
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Signaturen der Ansprechpartner</h1>
          <p className="muted">
            Die Signatur wird bei „Neue Stelle“ in „Öffentlich angezeigter Kontakt“ eingesetzt, sobald die
            Person als Ansprechpartner gewählt wird. Bereits gespeicherte Stellen ändern sich nicht.
          </p>
        </div>
      </div>
      <ErrorAlert error={rows.error} />
      <section className="card">
        <Field label="Person suchen" value={filter} onChange={(e) => setFilter(e.target.value)} />
        <div className="table-wrap" tabIndex={0} role="region" aria-label="Signaturen">
          <table className="table">
            <thead>
              <tr>
                <th>Person</th>
                <th>Signatur</th>
                <th>
                  <span className="sr-only">Aktion</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {visible.map((r) =>
                editing === r.user_id ? (
                  <tr key={r.user_id}>
                    <td colSpan={3}>
                      <SignatureEditor row={r} onDone={() => setEditing(null)} />
                    </td>
                  </tr>
                ) : (
                  <tr key={r.user_id}>
                    <td>{r.name}</td>
                    <td>
                      {r.signature ? (
                        <span className="pre-line">{r.signature}</span>
                      ) : (
                        <span className="muted">keine</span>
                      )}
                    </td>
                    <td>
                      <button
                        className="btn small"
                        onClick={() => setEditing(r.user_id)}
                        aria-label={`Signatur von ${r.name} bearbeiten`}
                      >
                        Bearbeiten
                      </button>
                    </td>
                  </tr>
                ),
              )}
              {visible.length === 0 && (
                <tr>
                  <td colSpan={3} className="muted">
                    Keine Personen gefunden.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </section>
    </>
  );
}

function SignatureEditor({ row, onDone }: { row: ContactSignature; onDone: () => void }) {
  const [value, setValue] = useState(row.signature ?? "");
  const save = useAction(
    (signature: string) => api.put(`/contact-signatures/${row.user_id}`, { signature }),
    [["contact-signatures"], ["contacts"]],
  );
  return (
    <div className="subform">
      <h2>Signatur von {row.name}</h2>
      <ErrorAlert error={save.error} />
      {!value.trim() && row.signature && <Alert kind="warn">Leer speichern entfernt die Signatur.</Alert>}
      <TextArea
        label="Signatur"
        rows={5}
        maxLength={1000}
        value={value}
        onChange={setValue}
        hint="Zum Beispiel Name, Funktion, Telefon und E-Mail. Erscheint öffentlich auf der Stellenseite."
        error={fieldError(save.error, "signature")}
      />
      <div className="row">
        <button
          className="btn primary"
          disabled={save.isPending}
          onClick={() => save.mutate(value, { onSuccess: onDone })}
        >
          Speichern
        </button>
        <button className="btn" onClick={onDone}>
          Abbrechen
        </button>
      </div>
    </div>
  );
}
