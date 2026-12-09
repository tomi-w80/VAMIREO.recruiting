"""Anmeldung, Abmeldung, eigenes Profil, Zwei-Faktor-Anmeldung, Passwortänderung."""

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.orm import Session

from app.authn import mfa, sessions
from app.authn.deps import authenticated, client_ip, public_endpoint
from app.authz.permissions import OBJECT_PERMISSIONS
from app.authz.principal import Principal, load_principal
from app.core.config import get_settings
from app.core.errors import AppError, bad_request
from app.db.session import get_db
from app.schemas.auth import (
    GrantOut,
    LoginRequest,
    MeOut,
    MeUser,
    MfaCode,
    MfaSetupOut,
    PasswordChange,
    RecoveryCodesOut,
)
from app.schemas.common import Message
from app.services import audit, users
from app.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["Anmeldung"])


def _set_cookie(response: Response, token: str) -> None:
    s = get_settings()
    response.set_cookie(
        s.session_cookie_name, token, httponly=True, secure=s.session_cookie_secure, samesite="strict", path="/"
    )


def _stage(principal: Principal) -> str:
    sess = principal.session
    if principal.user.must_change_password:
        return "password_change_required"
    if sess and sess.mfa_setup_required and not sess.mfa_passed:
        return "mfa_setup_required"
    if sess and sess.mfa_required and not sess.mfa_passed:
        return "mfa_required"
    return "full"


def _me(principal: Principal, token: str) -> MeOut:
    full = _stage(principal) == "full"
    return MeOut(
        user=MeUser.model_validate(principal.user),
        csrf_token=sessions.csrf_token_for(token),
        session_stage=_stage(principal),
        permissions=sorted(principal.permissions) if full else [],
        grants=[
            GrantOut(role_key=g.role_key, role_name=g.role_name, scope_type=g.scope_type, org_unit_id=g.org_unit_id)
            for g in principal.grants
        ]
        if full
        else [],
        has_business_role=bool(principal.permissions & OBJECT_PERMISSIONS),
    )


@router.post("/login", response_model=MeOut, dependencies=[Depends(public_endpoint())])
def login(body: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)) -> MeOut:
    result = auth_service.login(
        db, body.account_type, body.username, body.password, client_ip(request), request.headers.get("user-agent")
    )
    _set_cookie(response, result.token)
    return _me(load_principal(db, result.user, result.session, client_ip(request)), result.token)


@router.get("/me", response_model=MeOut)
def me(request: Request, principal: Principal = Depends(authenticated("any"))) -> MeOut:
    return _me(principal, request.state.session_token)


@router.post("/logout", response_model=Message)
def logout(
    request: Request,
    response: Response,
    principal: Principal = Depends(authenticated("any")),
    db: Session = Depends(get_db),
) -> Message:
    sess = db.merge(principal.active_session)
    auth_service.logout(db, sess, client_ip(request))
    response.delete_cookie(get_settings().session_cookie_name, path="/")
    return Message(message="Sie wurden abgemeldet.")


@router.post("/mfa/verify", response_model=MeOut)
def mfa_verify(
    body: MfaCode,
    request: Request,
    principal: Principal = Depends(authenticated("mfa_verify")),
    db: Session = Depends(get_db),
) -> MeOut:
    user = db.merge(principal.user)
    sess = db.merge(principal.active_session)
    ok = user.mfa_secret_enc is not None and mfa.verify_code(mfa.decrypt(user.mfa_secret_enc), body.code, user)
    used_recovery = False
    if not ok and user.mfa_enabled:
        ok = used_recovery = mfa.consume_recovery_code(user, body.code)
    if not ok:
        audit.record(db, "auth.mfa.failed", principal.actor, object_type="session", object_id=sess.id)
        db.commit()
        raise AppError(401, "mfa_invalid", "Der Code ist ungültig.", {"code": "Ungültig"})
    sess.mfa_passed = True
    audit.record(
        db,
        "auth.mfa.passed",
        principal.actor,
        object_type="session",
        object_id=sess.id,
        details={"recovery_code": used_recovery},
    )
    db.commit()
    return _me(load_principal(db, user, sess, principal.ip), request.state.session_token)


@router.post("/mfa/setup", response_model=MfaSetupOut)
def mfa_setup(principal: Principal = Depends(authenticated("mfa_setup")), db: Session = Depends(get_db)) -> MfaSetupOut:
    user = db.merge(principal.user)
    if user.mfa_enabled:
        raise bad_request("Die Zwei-Faktor-Anmeldung ist bereits eingerichtet.")
    secret = mfa.new_secret()
    user.mfa_pending_secret_enc = mfa.encrypt(secret)
    db.commit()
    uri, svg = mfa.provisioning(user, secret)
    return MfaSetupOut(secret=secret, otpauth_uri=uri, qr_svg=svg)


@router.post("/mfa/enable", response_model=RecoveryCodesOut)
def mfa_enable(
    body: MfaCode, principal: Principal = Depends(authenticated("mfa_setup")), db: Session = Depends(get_db)
) -> RecoveryCodesOut:
    user = db.merge(principal.user)
    if user.mfa_enabled or not user.mfa_pending_secret_enc:
        raise bad_request("Bitte starten Sie die Einrichtung erneut.")
    secret = mfa.decrypt(user.mfa_pending_secret_enc)
    if not mfa.verify_code(secret, body.code, user):
        raise AppError(400, "mfa_invalid", "Der Code ist ungültig.", {"code": "Ungültig"})
    codes, hashes = mfa.new_recovery_codes()
    user.mfa_secret_enc = user.mfa_pending_secret_enc
    user.mfa_pending_secret_enc = None
    user.mfa_enabled = True
    user.mfa_recovery_hashes = hashes
    if principal.session is not None:
        sess = db.merge(principal.active_session)
        sess.mfa_passed = True
        sess.mfa_setup_required = False
    audit.record(db, "user.mfa_enabled", principal.actor, object_type="user", object_id=user.id)
    db.commit()
    return RecoveryCodesOut(recovery_codes=codes)


@router.post("/mfa/disable", response_model=Message)
def mfa_disable(
    body: MfaCode, principal: Principal = Depends(authenticated()), db: Session = Depends(get_db)
) -> Message:
    user = db.merge(principal.user)
    from app.services.settings import get_system_settings

    if get_system_settings(db).mfa_required_for_admins and any(p.startswith("system.") for p in principal.permissions):
        raise bad_request("Für Ihr Konto ist die Zwei-Faktor-Anmeldung vorgeschrieben.")
    if (
        not user.mfa_enabled
        or user.mfa_secret_enc is None
        or not mfa.verify_code(mfa.decrypt(user.mfa_secret_enc), body.code, user)
    ):
        raise AppError(400, "mfa_invalid", "Der Code ist ungültig.", {"code": "Ungültig"})
    user.mfa_enabled = False
    user.mfa_secret_enc = None
    user.mfa_recovery_hashes = None
    user.mfa_last_step = None
    audit.record(db, "user.mfa_disabled", principal.actor, object_type="user", object_id=user.id)
    db.commit()
    return Message(message="Die Zwei-Faktor-Anmeldung wurde deaktiviert.")


@router.post("/password", response_model=Message)
def change_password(
    body: PasswordChange, principal: Principal = Depends(authenticated("password")), db: Session = Depends(get_db)
) -> Message:
    principal.user = db.merge(principal.user)
    users.change_own_password(db, principal, body.current_password, body.new_password)
    return Message(message="Ihr Passwort wurde geändert.")
