"""Bearbeitungsfristen und Eskalationsstufen je Aufgabentyp (DB-02, WORKFLOW_STATUSMATRIX §10).

Fehlt eine Zeile in `task_rules`, gelten die Standardwerte (3 / 5 / 10 Arbeitstage, OE-06).
"""

import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import TaskRule
from app.models.applications import TASK_TYPES

TASK_TYPE_LABELS: dict[str, str] = {
    "eingang_pruefen": "Neue Bewerbung prüfen",
    "fachbereich_sichten": "Bewerbung im Fachbereich sichten",
    "wiedervorlage": "Wiedervorlage",
    "freigabe_einladung": "Einladung freigeben",
    "freigabe_absage": "Absage freigeben",
    "widerspruch_klaeren": "Widersprüchliche Entscheidungen klären",
    "versand_fehlgeschlagen": "Fehlgeschlagene E-Mail",
    "beteiligung": "Beteiligung",
    "loeschsperre_pruefen": "Löschsperre prüfen",
    "dokument_pruefung_fehlgeschlagen": "Virenprüfung fehlgeschlagen",
    "unterlagen_ausstehend": "Angeforderte Unterlagen",
    "abschliessende_entscheidung": "Abschließende Entscheidung nach dem Gespräch",
}
# Aufgabentypen, die in Phase 3 entstehen und in der Konfiguration angezeigt werden
CONFIGURABLE = (
    "eingang_pruefen",
    "fachbereich_sichten",
    "wiedervorlage",
    "freigabe_einladung",
    "freigabe_absage",
    "widerspruch_klaeren",
    "versand_fehlgeschlagen",
    "dokument_pruefung_fehlgeschlagen",
    "unterlagen_ausstehend",
    "abschliessende_entscheidung",
)
assert set(CONFIGURABLE) <= set(TASK_TYPES)
assert set(TASK_TYPE_LABELS) == set(TASK_TYPES)


@dataclass(frozen=True)
class Rule:
    task_type: str
    deadline_business_days: int = 3
    level1_business_days: int = 3
    level2_business_days: int = 5
    level3_business_days: int = 10
    escalation_active: bool = True

    def level_days(self) -> tuple[int, int, int]:
        return (self.level1_business_days, self.level2_business_days, self.level3_business_days)


def get_rule(db: Session, task_type: str) -> Rule:
    row = db.get(TaskRule, task_type)
    if row is None:
        return Rule(task_type)
    return Rule(
        task_type,
        row.deadline_business_days,
        row.level1_business_days,
        row.level2_business_days,
        row.level3_business_days,
        row.escalation_active,
    )


def all_rules(db: Session) -> list[Rule]:
    stored = {r.task_type: r for r in db.execute(select(TaskRule)).scalars()}
    return [get_rule(db, t) if t in stored else Rule(t) for t in CONFIGURABLE]


def save_rule(db: Session, rule: Rule, user_id: uuid.UUID | None) -> None:
    row = db.get(TaskRule, rule.task_type)
    if row is None:
        row = TaskRule(task_type=rule.task_type)
        db.add(row)
    row.deadline_business_days = rule.deadline_business_days
    row.level1_business_days = rule.level1_business_days
    row.level2_business_days = rule.level2_business_days
    row.level3_business_days = rule.level3_business_days
    row.escalation_active = rule.escalation_active
    row.updated_by = user_id
