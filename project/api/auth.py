"""Authentication and server-side role resolution."""
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, HTTPException, status

from project.api.config import Settings, get_settings
from project.api.schemas import DevAccountOption, Role
from project.api.store import MarketplaceStore, get_store

_firebase_app = None


@dataclass(frozen=True)
class CurrentUser:
    uid: str
    email: str | None
    role: Role
    maker_id: str | None
    auth_mode: str


LOCAL_DEV_USERS: dict[str, tuple[Role, str, str | None]] = {
    "dev-buyer-1": ("buyer", "Demo Buyer (buyer@makewise.local)", None),
    "dev-buyer-2": ("buyer", "Second Buyer (buyer2@makewise.local)", None),
    "dev-maker-wood": ("maker", "Kotte Wood Studio (wood@makewise.local)", "wood"),
    "dev-maker-paint": ("maker", "Brush House (paint@makewise.local)", "paint"),
    "dev-maker-x": ("maker", "Loom Lane (loom@makewise.local)", "maker-x"),
}


def list_dev_accounts() -> list[DevAccountOption]:
    return [
        DevAccountOption(uid=uid, token=f"dev:{uid}", role=role, label=label, maker_id=maker_id)
        for uid, (role, label, maker_id) in LOCAL_DEV_USERS.items()
    ]


def _verify_firebase_token(token: str, settings: Settings) -> tuple[str, str | None]:
    global _firebase_app
    try:
        import firebase_admin
        from firebase_admin import auth, credentials
    except ImportError as exc:
        raise HTTPException(status_code=503, detail="Firebase Admin SDK is not installed.") from exc

    if _firebase_app is None:
        options = {"projectId": settings.firebase_project_id} if settings.firebase_project_id else None
        if settings.google_application_credentials:
            cred = credentials.Certificate(settings.google_application_credentials)
            _firebase_app = firebase_admin.initialize_app(cred, options=options)
        else:
            _firebase_app = firebase_admin.initialize_app(options=options)

    try:
        decoded = auth.verify_id_token(token)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
        ) from exc

    uid = str(decoded.get("uid") or decoded.get("sub") or "").strip()
    if not uid:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token missing UID.")
    email = decoded.get("email")
    return uid, str(email) if email else None


def get_current_user(
    authorization: Annotated[str | None, Header()] = None,
    settings: Settings = Depends(get_settings),
    store: MarketplaceStore = Depends(get_store),
) -> CurrentUser:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing Bearer authorization token.",
        )
    token = authorization.removeprefix("Bearer ").strip()
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Empty Bearer authorization token.",
        )

    if settings.firebase_enabled:
        uid, email = _verify_firebase_token(token, settings)
        account = store.get_account(uid)
        if not account:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Account is not provisioned with a MakeWise role.",
            )
        role, maker_id = account
        return CurrentUser(uid=uid, email=email, role=role, maker_id=maker_id, auth_mode="firebase")

    if settings.allow_local_dev_auth and token.startswith("dev:"):
        uid = token.removeprefix("dev:").strip()
        account = store.get_account(uid)
        if not account:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Unknown local dev account.",
            )
        role, maker_id = account
        dev_meta = LOCAL_DEV_USERS.get(uid)
        email = dev_meta[1] if dev_meta else f"{uid}@makewise.local"
        return CurrentUser(uid=uid, email=email, role=role, maker_id=maker_id, auth_mode="local_dev")

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid authentication token.",
    )


def require_buyer(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    if user.role != "buyer":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Buyer role required.")
    return user


def require_maker(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    if user.role != "maker" or not user.maker_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Maker role required.")
    return user
