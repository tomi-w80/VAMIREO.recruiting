import type { PersonRef } from "../../../api/types";

const initials = (label: string) =>
  label
    .replace(/\(.*\)/, "")
    .split(/[\s,]+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0]?.toUpperCase())
    .join("");

/** Person mit Passbild (OE-32: Bilder dürfen bei Zuständigkeiten angezeigt werden). */
export function PersonChip({ person, size = 28 }: { person: PersonRef | null; size?: number }) {
  if (!person) return <span className="muted">–</span>;
  const dim = { width: size, height: size, fontSize: size < 32 ? "0.7rem" : undefined };
  return (
    <span className="person-chip">
      {person.avatar_url ? (
        <img className="avatar" src={person.avatar_url} alt="" width={size} height={size} style={dim} />
      ) : (
        <span className="avatar initials" aria-hidden="true" style={dim}>
          {initials(person.label)}
        </span>
      )}
      <span>{person.label}</span>
    </span>
  );
}
