"""Datenschutz an der Bewerbung: Löschdatum, Löschsperren, Einschränkung, vorzeitige Löschung,
Datenauskunft (DS-01, DS-02), Bewerberpool (BP-01) und Beteiligung (BET-01).

Jede Aktion prüft das jeweilige Recht objektbezogen im Geltungsbereich (app.authz).
"""

import io
import json
import uuid
import zipfile
from datetime import date, datetime
from typing import Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import func, or_, select
from sqlalchemy.inspection import inspect
from sqlalchemy.orm import Session

from app.authn.deps import require_any_object_permission, require_object_permission
from app.authz.policy import application_condition, can_application, get_application, get_job
from app.authz.principal import Principal
from app.core.errors import conflict, forbidden, not_found
from app.core.time import berlin_today, format_berlin, utcnow
from app.db.session import get_db
from app.models import (
    Application,
    ApplicationDocument,
    ApprovalRequest,
    Assignment,
    Consent,
    Decision,
    EmailMessage,
    FollowUp,
    Interview,
    JobPosting,
    LegalHold,
    Note,
    PoolEntry,
    PoolMatch,
    PrivacyNotice,
    Rating,
    Role,
    StatusHistory,
    User,
)
from app.models.privacy import CONSENT_CHANNELS
from app.services import approvals, audit, documents, pool, retention
from app.workers.trigger import MAIL, trigger
from app.workflow import engine
from app.workflow.transitions import STATUS_LABELS

router = APIRouter(tags=["Datenschutz, Pool und Beteiligung"])

VIEW_PERMISSIONS = (
    "application.read",
    "retention.read",
    "dsr.manage",
    "application.legal_hold.manage",
    "application.delete",
    "pool.read",
)
RULE_LABELS = {
    "abgelehnt": "Absage",
    "zurueckgezogen": "Rückzug",
    "eingestellt": "Einstellung (ab Eintritt)",
    "abgeschlossen": "Administrativer Abschluss",
    "pool": "Bewerberpool",
    "vorzeitig": "Vorzeitige Löschung",
    "journal": "Erneute Anwendung nach Wiederherstellung",
}
CHANNEL_LABELS = {
    "portal": "Persönlicher Link im Portal",
    "schriftlich": "Schriftlich",
    "email": "E-Mail",
    "persoenlich": "Persönlich",
    "telefon": "Telefon",
    "sonstige": "Sonstige",
}


def _names(db: Session, ids: set[uuid.UUID | None]) -> dict[uuid.UUID, str]:
    ids_ = {i for i in ids if i}
    if not ids_:
        return {}
    return {u.id: u.display_name for u in db.execute(select(User).where(User.id.in_(ids_))).scalars()}


def _visible_app(db: Session, principal: Principal, application_id: uuid.UUID) -> Application:
    for perm in VIEW_PERMISSIONS:
        if principal.holds(perm) and can_application(db, principal, perm, application_id):
            app = db.get(Application, application_id)
            if app is not None:
                return app
    raise not_found()


# --------------------------------------------------------------------------- Übersicht


class HoldOut(BaseModel):
    id: uuid.UUID
    reason: str | None
    review_at: date
    created_at: datetime
    created_by_name: str | None


class ConsentOut(BaseModel):
    id: uuid.UUID
    state: str
    channel: str | None
    channel_label: str | None
    requested_at: datetime | None
    request_expires_at: datetime | None
    granted_at: datetime | None
    valid_until: date | None
    withdrawn_at: datetime | None
    declined_at: datetime | None
    expired_at: datetime | None
    notice_version: int | None


class MatchOut(BaseModel):
    job_posting_id: uuid.UUID
    job_title: str
    matched_at: datetime


class PoolEntryOut(BaseModel):
    id: uuid.UUID
    tags: list[str]
    remark: str | None
    added_at: datetime
    added_by_name: str | None
    matches: list[MatchOut]


class ApprovalOut(BaseModel):
    id: uuid.UUID
    rule_name: str
    required: bool
    status: str
    role_name: str | None
    requested_at: datetime
    decided_at: datetime | None
    decided_by_name: str | None
    comment: str | None
    can_decide: bool


class Capabilities(BaseModel):
    manage_holds: bool
    restrict: bool
    delete: bool
    export: bool
    pool_manage: bool


class PrivacyOut(BaseModel):
    number: str
    status: str
    status_label: str
    closed: bool
    retention_until: date | None
    retention_rule: str | None
    retention_rule_label: str | None
    blockers: list[str]
    holds: list[HoldOut]
    restricted_at: datetime | None
    restriction_reason: str | None
    consents: list[ConsentOut]
    pool_entry: PoolEntryOut | None
    pool_possible: bool
    approvals: list[ApprovalOut]
    can: Capabilities


def _privacy_out(db: Session, principal: Principal, app: Application) -> PrivacyOut:
    def can(perm: str) -> bool:
        return principal.holds(perm) and can_application(db, principal, perm, app.id)

    holds_perm = can("application.legal_hold.manage")
    read = can("application.read")
    pool_read = read or can("pool.read")
    holds = retention.active_holds(db, app.id)
    consents = pool.consents_of(db, app.id) if pool_read or can("dsr.manage") else []
    entry = pool.active_entry(db, app.id) if pool_read else None
    reqs = approvals.requests_of(db, app.id) if read else []
    names = _names(
        db, {h.created_by for h in holds} | {r.decided_by for r in reqs} | ({entry.added_by} if entry else set())
    )
    notices = {
        n.id: n.version
        for n in db.execute(
            select(PrivacyNotice).where(PrivacyNotice.id.in_([c.privacy_notice_id for c in consents]))
        ).scalars()
    }
    roles = {r.id: r.name for r in db.execute(select(Role)).scalars()}
    matches: list[MatchOut] = []
    if entry is not None:
        for m, job in db.execute(
            select(PoolMatch, JobPosting)
            .join(JobPosting, JobPosting.id == PoolMatch.job_posting_id)
            .where(PoolMatch.pool_entry_id == entry.id)
            .order_by(PoolMatch.matched_at)
        ).all():
            matches.append(MatchOut(job_posting_id=job.id, job_title=job.title, matched_at=m.matched_at))
    return PrivacyOut(
        number=app.number,
        status=app.status,
        status_label=STATUS_LABELS.get(app.status, app.status),
        closed=app.closed_at is not None,
        retention_until=app.retention_until,
        retention_rule=app.retention_rule,
        retention_rule_label=RULE_LABELS.get(app.retention_rule or ""),
        blockers=retention.blockers(db, app),
        holds=[
            HoldOut(
                id=h.id,
                reason=h.reason if holds_perm else None,
                review_at=h.review_at,
                created_at=h.created_at,
                created_by_name=names.get(h.created_by) if h.created_by else None,
            )
            for h in holds
        ],
        restricted_at=app.restricted_at,
        restriction_reason=app.restriction_reason if (can("application.restrict") or can("dsr.manage")) else None,
        consents=[
            ConsentOut(
                id=c.id,
                state=pool.portal_state(c),
                channel=c.channel,
                channel_label=CHANNEL_LABELS.get(c.channel or ""),
                requested_at=c.requested_at,
                request_expires_at=c.request_expires_at,
                granted_at=c.granted_at,
                valid_until=c.valid_until,
                withdrawn_at=c.withdrawn_at,
                declined_at=c.declined_at,
                expired_at=c.expired_at,
                notice_version=notices.get(c.privacy_notice_id),
            )
            for c in consents
        ],
        pool_entry=PoolEntryOut(
            id=entry.id,
            tags=list(entry.tags or []),
            remark=entry.remark,
            added_at=entry.added_at,
            added_by_name=names.get(entry.added_by) if entry.added_by else None,
            matches=matches,
        )
        if entry
        else None,
        pool_possible=app.status in pool.POOL_SOURCES and app.restricted_at is None,
        approvals=[
            ApprovalOut(
                id=r.id,
                rule_name=r.rule_name,
                required=r.required,
                status=r.status,
                role_name=roles.get(r.approver_role_id),
                requested_at=r.requested_at,
                decided_at=r.decided_at,
                decided_by_name=names.get(r.decided_by) if r.decided_by else None,
                comment=r.comment,
                can_decide=approvals.can_decide(principal, r),
            )
            for r in reqs
        ],
        can=Capabilities(
            manage_holds=holds_perm,
            restrict=can("application.restrict"),
            delete=can("application.delete"),
            export=can("dsr.manage"),
            pool_manage=can("pool.manage"),
        ),
    )


@router.get("/applications/{application_id}/privacy", response_model=PrivacyOut)
def privacy_info(
    application_id: uuid.UUID,
    principal: Principal = Depends(require_any_object_permission(*VIEW_PERMISSIONS)),
    db: Session = Depends(get_db),
) -> PrivacyOut:
    app = _visible_app(db, principal, application_id)
    return _privacy_out(db, principal, app)


# --------------------------------------------------------------------------- Löschsperren


class HoldIn(BaseModel):
    reason: str = Field(min_length=1, max_length=2000)
    review_at: date


class ReasonIn(BaseModel):
    reason: str = Field(min_length=1, max_length=2000)


class ReviewIn(BaseModel):
    review_at: date


def _hold(db: Session, app: Application, hold_id: uuid.UUID) -> LegalHold:
    hold = db.get(LegalHold, hold_id)
    if hold is None or hold.application_id != app.id:
        raise not_found()
    return hold


_HOLD = "application.legal_hold.manage"


@router.post("/applications/{application_id}/holds", response_model=PrivacyOut, status_code=201)
def create_hold(
    application_id: uuid.UUID,
    body: HoldIn,
    principal: Principal = Depends(require_object_permission(_HOLD)),
    db: Session = Depends(get_db),
) -> PrivacyOut:
    app = get_application(db, principal, _HOLD, application_id)
    retention.add_hold(db, app, body.reason, body.review_at, principal.actor)
    db.commit()
    return _privacy_out(db, principal, app)


@router.post("/applications/{application_id}/holds/{hold_id}/release", response_model=PrivacyOut)
def release_hold(
    application_id: uuid.UUID,
    hold_id: uuid.UUID,
    body: ReasonIn,
    principal: Principal = Depends(require_object_permission(_HOLD)),
    db: Session = Depends(get_db),
) -> PrivacyOut:
    app = get_application(db, principal, _HOLD, application_id)
    retention.release_hold(db, _hold(db, app, hold_id), body.reason, principal.actor)
    db.commit()
    return _privacy_out(db, principal, app)


@router.post("/applications/{application_id}/holds/{hold_id}/extend", response_model=PrivacyOut)
def extend_hold(
    application_id: uuid.UUID,
    hold_id: uuid.UUID,
    body: ReviewIn,
    principal: Principal = Depends(require_object_permission(_HOLD)),
    db: Session = Depends(get_db),
) -> PrivacyOut:
    app = get_application(db, principal, _HOLD, application_id)
    retention.extend_hold(db, _hold(db, app, hold_id), body.review_at, principal.actor)
    db.commit()
    return _privacy_out(db, principal, app)


# --------------------------------------------------------------------------- Einschränkung und Löschung


@router.post("/applications/{application_id}/restriction", response_model=PrivacyOut)
def restrict(
    application_id: uuid.UUID,
    body: ReasonIn,
    principal: Principal = Depends(require_object_permission("application.restrict")),
    db: Session = Depends(get_db),
) -> PrivacyOut:
    app = get_application(db, principal, "application.restrict", application_id)
    if app.pending_transition:
        raise conflict("Für diese Bewerbung ist ein Versand ausstehend. Bitte brechen Sie ihn zuerst ab.")
    retention.set_restriction(db, app, body.reason, principal.actor)
    db.commit()
    return _privacy_out(db, principal, app)


@router.delete("/applications/{application_id}/restriction", response_model=PrivacyOut)
def lift_restriction(
    application_id: uuid.UUID,
    principal: Principal = Depends(require_object_permission("application.restrict")),
    db: Session = Depends(get_db),
) -> PrivacyOut:
    app = get_application(db, principal, "application.restrict", application_id)
    retention.lift_restriction(db, app, principal.actor)
    db.commit()
    return _privacy_out(db, principal, app)


class DeleteIn(BaseModel):
    reason: str = Field(min_length=1, max_length=2000)
    confirm_number: str = Field(min_length=1, max_length=30)


class DeleteOut(BaseModel):
    deleted: bool
    number: str


@router.post("/applications/{application_id}/delete", response_model=DeleteOut)
def delete_application(
    application_id: uuid.UUID,
    body: DeleteIn,
    principal: Principal = Depends(require_object_permission("application.delete")),
    db: Session = Depends(get_db),
) -> DeleteOut:
    app = db.execute(
        select(Application)
        .where(Application.id == application_id, application_condition(principal, "application.delete"))
        .with_for_update()
    ).scalar_one_or_none()
    if app is None:
        raise not_found()
    number = app.number
    retention.manual_delete(db, app, body.reason, body.confirm_number, principal.actor)
    return DeleteOut(deleted=True, number=number)


# --------------------------------------------------------------------------- Datenauskunft (Art. 15, Art. 20 DSGVO)

_EXPORT_SKIP = {
    "token_hash",
    "upload_token_hash",
    "storage_key",
    "submission_key",
    "idempotency_key",
    "ics_content",
    "version",
    "pending_transition",
}


def _row(obj: object) -> dict:
    mapper = inspect(obj).mapper
    return {c.key: getattr(obj, c.key) for c in mapper.column_attrs if c.key not in _EXPORT_SKIP}


def _rows(db: Session, model, application_id: uuid.UUID) -> list[dict]:  # noqa: ANN001
    return [_row(x) for x in db.execute(select(model).where(model.application_id == application_id)).scalars()]


@router.get("/applications/{application_id}/dsr-export")
def dsr_export(
    application_id: uuid.UUID,
    principal: Principal = Depends(require_object_permission("dsr.manage")),
    db: Session = Depends(get_db),
) -> Response:
    """Datenauskunft als ZIP (data.json und geprüfte Dokumente). Wird nicht gespeichert, nur protokolliert."""
    app = get_application(db, principal, "dsr.manage", application_id)
    data = {
        "hinweis": (
            "Datenauskunft aus VAMIREO.recruiting. Vor der Herausgabe auf Angaben zu Dritten prüfen "
            "(z. B. Namen von Beschäftigten in Notizen)."
        ),
        "erstellt_am": format_berlin(utcnow()),
        "bewerbung": _row(app),
        "statusverlauf": _rows(db, StatusHistory, app.id),
        "zuweisungen": _rows(db, Assignment, app.id),
        "entscheidungen": _rows(db, Decision, app.id),
        "wiedervorlagen": _rows(db, FollowUp, app.id),
        "notizen": _rows(db, Note, app.id),
        "bewertungen": _rows(db, Rating, app.id),
        "termine": _rows(db, Interview, app.id),
        "nachrichten": _rows(db, EmailMessage, app.id),
        "einwilligungen": _rows(db, Consent, app.id),
        "bewerberpool": _rows(db, PoolEntry, app.id),
        "beteiligungen": _rows(db, ApprovalRequest, app.id),
        "loeschsperren": _rows(db, LegalHold, app.id),
    }
    doc_meta: list[dict] = []
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        docs = db.execute(select(ApplicationDocument).where(ApplicationDocument.application_id == app.id)).scalars()
        for i, doc in enumerate(docs, start=1):
            meta = _row(doc)
            if doc.scan_status == "clean":
                try:
                    path = documents.open_clean(doc)
                    name = f"dokumente/{i:02d}_{documents.clean_filename(doc.original_filename)}"
                    z.write(path, name)
                    meta["datei_im_export"] = name
                except OSError:
                    meta["datei_im_export"] = "Datei nicht verfügbar"
            else:
                meta["datei_im_export"] = "Nicht enthalten (nicht als unbedenklich geprüft)"
            doc_meta.append(meta)
        data["dokumente"] = doc_meta
        z.writestr("data.json", json.dumps(data, ensure_ascii=False, indent=2, default=str))
    audit.record(db, "dsr.exported", principal.actor, object_type="application", object_id=app.id)
    db.commit()
    return Response(
        buf.getvalue(),
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="Datenauskunft_{app.number}.zip"',
            "Cache-Control": "no-store",
        },
    )


# --------------------------------------------------------------------------- Bewerberpool an der Bewerbung

_POOL = "pool.manage"


class RecordConsentIn(BaseModel):
    channel: Literal[CONSENT_CHANNELS[1:]] = "schriftlich"  # type: ignore[valid-type]
    granted_on: date
    reference: str | None = Field(default=None, max_length=200)


class WithdrawIn(BaseModel):
    channel: Literal[CONSENT_CHANNELS] = "schriftlich"  # type: ignore[valid-type]


class EntryIn(BaseModel):
    tags: list[str] = Field(default_factory=list, max_length=20)
    remark: str | None = Field(default=None, max_length=2000)


class EndIn(BaseModel):
    reason: Literal["manuell"] = "manuell"


class MatchIn(BaseModel):
    job_posting_id: uuid.UUID


def _pool_app(db: Session, principal: Principal, application_id: uuid.UUID) -> Application:
    return get_application(db, principal, _POOL, application_id)


@router.post("/applications/{application_id}/pool/consent-request", response_model=PrivacyOut)
def request_consent(
    application_id: uuid.UUID,
    principal: Principal = Depends(require_object_permission(_POOL)),
    db: Session = Depends(get_db),
) -> PrivacyOut:
    app = _pool_app(db, principal, application_id)
    pool.request_consent(db, app, principal.actor)
    db.commit()
    trigger(MAIL)
    return _privacy_out(db, principal, app)


@router.post("/applications/{application_id}/pool/consents", response_model=PrivacyOut, status_code=201)
def record_consent(
    application_id: uuid.UUID,
    body: RecordConsentIn,
    principal: Principal = Depends(require_object_permission(_POOL)),
    db: Session = Depends(get_db),
) -> PrivacyOut:
    app = _pool_app(db, principal, application_id)
    pool.record_consent(db, app, body.channel, body.granted_on, body.reference, principal.actor)
    db.commit()
    return _privacy_out(db, principal, app)


@router.post("/applications/{application_id}/pool/consents/{consent_id}/withdraw", response_model=PrivacyOut)
def withdraw_consent(
    application_id: uuid.UUID,
    consent_id: uuid.UUID,
    body: WithdrawIn,
    principal: Principal = Depends(require_object_permission(_POOL)),
    db: Session = Depends(get_db),
) -> PrivacyOut:
    app = _pool_app(db, principal, application_id)
    consent = db.get(Consent, consent_id)
    if consent is None or consent.application_id != app.id:
        raise not_found()
    pool.withdraw(db, consent, body.channel, principal.actor)
    db.commit()
    return _privacy_out(db, principal, app)


def _entry(db: Session, app: Application) -> PoolEntry:
    entry = pool.active_entry(db, app.id)
    if entry is None:
        raise not_found()
    return entry


@router.post("/applications/{application_id}/pool/entry", response_model=PrivacyOut, status_code=201)
def add_to_pool(
    application_id: uuid.UUID,
    body: EntryIn,
    principal: Principal = Depends(require_object_permission(_POOL)),
    db: Session = Depends(get_db),
) -> PrivacyOut:
    app = _pool_app(db, principal, application_id)
    pool.add_to_pool(db, app, body.tags, body.remark, principal.actor)
    db.commit()
    return _privacy_out(db, principal, app)


@router.patch("/applications/{application_id}/pool/entry", response_model=PrivacyOut)
def update_entry(
    application_id: uuid.UUID,
    body: EntryIn,
    principal: Principal = Depends(require_object_permission(_POOL)),
    db: Session = Depends(get_db),
) -> PrivacyOut:
    app = _pool_app(db, principal, application_id)
    pool.update_entry(db, _entry(db, app), body.tags, body.remark, principal.actor)
    db.commit()
    return _privacy_out(db, principal, app)


@router.post("/applications/{application_id}/pool/entry/end", response_model=PrivacyOut)
def end_entry(
    application_id: uuid.UUID,
    body: EndIn,
    principal: Principal = Depends(require_object_permission(_POOL)),
    db: Session = Depends(get_db),
) -> PrivacyOut:
    app = _pool_app(db, principal, application_id)
    pool.end_entry(db, _entry(db, app), body.reason, principal.actor)
    db.commit()
    return _privacy_out(db, principal, app)


@router.post("/applications/{application_id}/pool/entry/matches", response_model=PrivacyOut, status_code=201)
def match_job(
    application_id: uuid.UUID,
    body: MatchIn,
    principal: Principal = Depends(require_object_permission(_POOL)),
    db: Session = Depends(get_db),
) -> PrivacyOut:
    app = _pool_app(db, principal, application_id)
    job = get_job(db, principal, "job.read", body.job_posting_id)
    pool.match_job(db, _entry(db, app), job, principal.actor)
    db.commit()
    return _privacy_out(db, principal, app)


# --------------------------------------------------------------------------- Beteiligung


class DecideIn(BaseModel):
    decision: Literal["erteilt", "verweigert"]
    comment: str | None = Field(default=None, max_length=2000)


@router.post("/applications/{application_id}/approvals/{request_id}/decide", response_model=PrivacyOut)
def decide_approval(
    application_id: uuid.UUID,
    request_id: uuid.UUID,
    body: DecideIn,
    principal: Principal = Depends(require_object_permission("approval.decide")),
    db: Session = Depends(get_db),
) -> PrivacyOut:
    app = get_application(db, principal, "application.read", application_id)
    engine.ensure_not_restricted(app)
    req = db.execute(
        select(ApprovalRequest).where(ApprovalRequest.id == request_id).with_for_update()
    ).scalar_one_or_none()
    if req is None or req.application_id != app.id:
        raise not_found()
    approvals.decide(db, principal, req, body.decision, body.comment)
    db.commit()
    db.refresh(app)
    return _privacy_out(db, principal, app)


# --------------------------------------------------------------------------- Pool-Suche


class PoolItem(BaseModel):
    application_id: uuid.UUID
    number: str
    name: str
    job_title: str | None
    tags: list[str]
    remark: str | None
    added_at: datetime
    valid_until: date | None
    matches: int


class PoolPage(BaseModel):
    items: list[PoolItem]
    total: int
    tags: list[str]


@router.get("/pool", response_model=PoolPage)
def search_pool(
    q: str | None = Query(default=None, max_length=100),
    tag: str | None = Query(default=None, max_length=50),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    principal: Principal = Depends(require_object_permission("pool.read")),
    db: Session = Depends(get_db),
) -> PoolPage:
    today = berlin_today()
    base = (
        select(PoolEntry, Application, Consent)
        .join(Application, Application.id == PoolEntry.application_id)
        .join(Consent, Consent.id == PoolEntry.consent_id)
        .where(
            PoolEntry.status == "aktiv",
            Consent.state == "erteilt",
            Consent.valid_until >= today,
            Application.restricted_at.is_(None),
            application_condition(principal, "pool.read"),
        )
    )
    if q:
        like = f"%{q.strip()}%"
        base = base.where(
            or_(
                Application.number.ilike(like),
                Application.first_name.ilike(like),
                Application.last_name.ilike(like),
                Application.job_title.ilike(like),
                PoolEntry.remark.ilike(like),
                func.array_to_string(PoolEntry.tags, " ").ilike(like),
            )
        )
    if tag:
        base = base.where(PoolEntry.tags.contains([tag]))
    total = db.execute(select(func.count()).select_from(base.subquery())).scalar_one()
    rows = db.execute(base.order_by(PoolEntry.added_at.desc()).offset(offset).limit(limit)).all()
    counts = dict(
        db.execute(
            select(PoolMatch.pool_entry_id, func.count())
            .where(PoolMatch.pool_entry_id.in_([e.id for e, _, _ in rows]))
            .group_by(PoolMatch.pool_entry_id)
        ).all()
    )
    tag_rows = db.execute(
        select(func.unnest(PoolEntry.tags).label("t"))
        .join(Application, Application.id == PoolEntry.application_id)
        .where(PoolEntry.status == "aktiv", application_condition(principal, "pool.read"))
        .distinct()
    ).scalars()
    return PoolPage(
        items=[
            PoolItem(
                application_id=a.id,
                number=a.number,
                name=f"{a.first_name} {a.last_name}",
                job_title=a.job_title,
                tags=list(e.tags or []),
                remark=e.remark,
                added_at=e.added_at,
                valid_until=c.valid_until,
                matches=counts.get(e.id, 0),
            )
            for e, a, c in rows
        ],
        total=total,
        tags=sorted(set(tag_rows), key=str.lower),
    )


# --------------------------------------------------------------------------- Löschübersicht


class UpcomingItem(BaseModel):
    application_id: uuid.UUID
    number: str
    status_label: str
    retention_until: date
    retention_rule_label: str | None
    blockers: list[str]
    restricted: bool


@router.get("/retention/upcoming", response_model=list[UpcomingItem])
def upcoming_deletions(
    days: int = Query(default=60, ge=1, le=730),
    principal: Principal = Depends(require_object_permission("retention.read")),
    db: Session = Depends(get_db),
) -> list[UpcomingItem]:
    """Bewerbungen mit Löschdatum in den nächsten Tagen oder überfällig (z. B. wegen Sperre)."""
    limit_day = date.fromordinal(berlin_today().toordinal() + days)
    apps = db.execute(
        select(Application)
        .where(
            Application.retention_until.is_not(None),
            Application.retention_until <= limit_day,
            application_condition(principal, "retention.read"),
        )
        .order_by(Application.retention_until)
        .limit(500)
    ).scalars()
    return [
        UpcomingItem(
            application_id=a.id,
            number=a.number,
            status_label=STATUS_LABELS.get(a.status, a.status),
            retention_until=a.retention_until,
            retention_rule_label=RULE_LABELS.get(a.retention_rule or ""),
            blockers=retention.blockers(db, a),
            restricted=a.restricted_at is not None,
        )
        for a in apps
    ]


class DeletionLogOut(BaseModel):
    id: uuid.UUID
    application_number: str
    deleted_at: datetime
    kind: str
    rule: str
    rule_label: str | None
    executed_by_name: str | None
    items: dict


class DeletionLogPage(BaseModel):
    items: list[DeletionLogOut]
    total: int


@router.get("/retention/deletion-log", response_model=DeletionLogPage)
def deletion_log(
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=50, ge=1, le=200),
    principal: Principal = Depends(require_object_permission("retention.read")),
    db: Session = Depends(get_db),
) -> DeletionLogPage:
    """Löschnachweise enthalten keine Personendaten; sichtbar nur mit globalem Geltungsbereich."""
    from app.models import DeletionLog

    if not any(g.scope_type == "global" for g in principal.grants_for("retention.read")):
        raise forbidden("Löschnachweise sind nur mit globalem Geltungsbereich einsehbar.")
    total = db.execute(select(func.count()).select_from(DeletionLog)).scalar_one()
    rows = list(
        db.execute(select(DeletionLog).order_by(DeletionLog.deleted_at.desc()).offset(offset).limit(limit)).scalars()
    )
    names = _names(db, {r.executed_by for r in rows})
    return DeletionLogPage(
        items=[
            DeletionLogOut(
                id=r.id,
                application_number=r.application_number,
                deleted_at=r.deleted_at,
                kind=r.kind,
                rule=r.rule,
                rule_label=RULE_LABELS.get(r.rule),
                executed_by_name=names.get(r.executed_by)
                if r.executed_by
                else ("System" if r.kind != "vorzeitig" else None),
                items=r.items or {},
            )
            for r in rows
        ],
        total=total,
    )
