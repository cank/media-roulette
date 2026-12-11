"""Signing in to a service so the app can open items in it directly (today: Qobuz).

    GET    /api/services/{service}/login      are you signed in?
    PUT    /api/services/{service}/login      sign in with a token (checked with the service first)
    DELETE /api/services/{service}/login      sign out (forget the token)
    GET    /api/items/{id}/direct/{service}   the item's own page in the service, if it has one

Logins are kept on this machine only; see services/qobuz.py.
"""

from types import ModuleType

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import MediaItem
from ..schemas import DirectLink, ServiceLoginIn, ServiceLoginOut
from ..services import qobuz

router = APIRouter(tags=["services"])

PROVIDERS: dict[str, ModuleType] = {"qobuz": qobuz}


def _provider(service: str) -> ModuleType:
    provider = PROVIDERS.get(service)
    if provider is None:
        raise HTTPException(404, f"{service} doesn't support signing in")
    return provider


@router.get("/api/services/{service}/login", response_model=ServiceLoginOut)
def login_status(service: str) -> ServiceLoginOut:
    return ServiceLoginOut(service=service, connected=_provider(service).load() is not None)


@router.put("/api/services/{service}/login", response_model=ServiceLoginOut)
def login(service: str, body: ServiceLoginIn) -> ServiceLoginOut:
    provider = _provider(service)
    try:
        provider.connect(body.token)
    except provider.QobuzError as e:
        raise HTTPException(422, str(e)) from e
    return ServiceLoginOut(service=service, connected=True)


@router.delete("/api/services/{service}/login", response_model=ServiceLoginOut)
def logout(service: str) -> ServiceLoginOut:
    _provider(service).forget()
    return ServiceLoginOut(service=service, connected=False)


@router.get("/api/items/{item_id}/direct/{service}", response_model=DirectLink)
def direct_link(item_id: int, service: str, db: Session = Depends(get_db)) -> DirectLink:
    provider = _provider(service)
    item = db.get(MediaItem, item_id)
    if item is None:
        raise HTTPException(404, "Item not found")
    try:
        return DirectLink(url=provider.album_url(item.id, item.creator, item.title))
    except provider.NotConnected as e:
        raise HTTPException(409, str(e)) from e
    except provider.QobuzError as e:
        raise HTTPException(502, str(e)) from e
