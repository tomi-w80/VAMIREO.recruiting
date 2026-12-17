/**
 * Rubriken einer Bewerbung (0.5.6). Die Personalabteilung ordnet sie zu; es gibt keine automatische Zuordnung.
 * Muss mit `RUBRICS` in backend/app/workflow/engine.py übereinstimmen.
 */
export const RUBRICS: Record<string, string> = { bfd: "Bundesfreiwilligendienst" };

export const RUBRIC_OPTIONS = [
  { value: "", label: "Keine" },
  ...Object.entries(RUBRICS).map(([value, label]) => ({ value, label })),
];
