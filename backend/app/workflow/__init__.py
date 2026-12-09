"""Statusübergänge der Bewerbungen – einzige Stelle, die `applications.status` ändert (CLAUDE.md, Regel 4).

Die Übergänge entsprechen docs/WORKFLOW_STATUSMATRIX.md. Umgesetzt ist bisher T01 (Eingang);
weitere Übergänge folgen mit Phase 3.
"""

from app.workflow.intake import IntakeResult, record_intake

__all__ = ["IntakeResult", "record_intake"]
