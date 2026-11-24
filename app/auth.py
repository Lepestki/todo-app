import uuid
from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession
from authlib.integrations.starlette_client import OAuth
from starlette.middleware.sessions import SessionMiddleware

from app import crud
from app.database import get_db, settings

router = APIRouter()
oauth = OAuth()

SESSION_MAX_AGE = 60 * 60 * 24 * 30  # 30 дней


def setup_auth(app):
    # Сессии нужны всегда: в них хранится и вход через Keycloak,
    # и идентификатор гостя
    app.add_middleware(
        SessionMiddleware,
        secret_key=settings.SESSION_SECRET,
        max_age=SESSION_MAX_AGE,
        same_site="lax",
    )

    if not settings.KEYCLOAK_ENABLED:
        return

    oauth.register(
        name="keycloak",
        client_id=settings.KEYCLOAK_CLIENT_ID,
        client_secret=settings.KEYCLOAK_CLIENT_SECRET,
        server_metadata_url=(
            f"{settings.KEYCLOAK_SERVER_URL}/realms/{settings.KEYCLOAK_REALM}"
            "/.well-known/openid-configuration"
        ),
        client_kwargs={"scope": "openid profile email"},
    )


class KeycloakUser:
    def __init__(self, sub: str, username: str, roles: list[str], is_guest: bool = False):
        self.sub = sub
        self.username = username
        self.roles = roles
        self.is_guest = is_guest


async def get_current_user(request: Request) -> KeycloakUser:
    """Вошедший пользователь, а если не вошёл — гость со своим id в cookie."""
    user_data = request.session.get("user")
    if user_data:
        return KeycloakUser(
            sub=user_data.get("sub", ""),
            username=user_data.get("username", "unknown"),
            roles=user_data.get("roles", []),
        )

    guest_id = request.session.get("guest_id")
    if not guest_id:
        guest_id = uuid.uuid4().hex
        request.session["guest_id"] = guest_id
    return KeycloakUser(
        sub=f"guest:{guest_id}", username="Гость", roles=[], is_guest=True
    )


@router.get("/auth/login")
async def login(request: Request):
    if not settings.KEYCLOAK_ENABLED:
        return RedirectResponse(url="/")
    redirect_uri = str(request.url_for("auth_callback"))
    return await oauth.keycloak.authorize_redirect(request, redirect_uri)


@router.get("/auth/register")
async def register(request: Request):
    """Открывает форму регистрации Keycloak (в realm должна быть
    включена опция User registration)."""
    if not settings.KEYCLOAK_ENABLED:
        return RedirectResponse(url="/")
    redirect_uri = str(request.url_for("auth_callback"))
    rv = await oauth.keycloak.create_authorization_url(redirect_uri)
    await oauth.keycloak.save_authorize_data(request, redirect_uri=redirect_uri, **rv)
    url = rv["url"].replace(
        "/protocol/openid-connect/auth", "/protocol/openid-connect/registrations", 1
    )
    return RedirectResponse(url, status_code=302)


@router.get("/auth/callback", name="auth_callback")
async def auth_callback(request: Request, db: AsyncSession = Depends(get_db)):
    try:
        token = await oauth.keycloak.authorize_access_token(request)
    except Exception as e:
        return JSONResponse({"error": str(e)}, status_code=400)

    userinfo = token.get("userinfo") or {}
    sub = userinfo.get("sub", "")

    # Задачи, созданные гостем в этом браузере, переходят к его аккаунту
    guest_id = request.session.pop("guest_id", None)
    if guest_id and sub:
        await crud.claim_todos(db, f"guest:{guest_id}", sub)

    # В cookie-сессии лимит ~4 КБ, поэтому храним только нужное
    request.session["user"] = {
        "sub": sub,
        "username": userinfo.get("preferred_username", "unknown"),
        "roles": userinfo.get("realm_access", {}).get("roles", []),
    }
    request.session["id_token"] = token.get("id_token", "")
    return RedirectResponse(url="/")


@router.get("/auth/logout")
async def logout(request: Request):
    id_token = request.session.get("id_token", "")
    request.session.clear()

    if not settings.KEYCLOAK_ENABLED:
        return RedirectResponse(url="/")

    # Завершаем сессию и в самом Keycloak. post_logout_redirect_uri должен
    # быть добавлен в Valid post logout redirect URIs клиента.
    metadata = await oauth.keycloak.load_server_metadata()
    end_session = metadata.get("end_session_endpoint")
    if not end_session:
        return RedirectResponse(url="/")

    params = {
        "post_logout_redirect_uri": str(request.base_url),
        "client_id": settings.KEYCLOAK_CLIENT_ID,
    }
    if id_token:
        params["id_token_hint"] = id_token
    return RedirectResponse(url=f"{end_session}?{urlencode(params)}")
