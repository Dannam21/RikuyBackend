import re
from dataclasses import dataclass
from typing import TYPE_CHECKING, Annotated

from anyio import fail_after, to_thread
from fastapi import Depends, Request, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.errors import api_error

if TYPE_CHECKING:
    from app.core.config import Settings

bearer = HTTPBearer(auto_error=False, scheme_name="FirebaseIDToken", bearerFormat="JWT")
TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+")
# Firebase Auth Emulator issues unsigned tokens ("header.payload."). Accepted only when the
# emulator is configured, which Settings restricts to development/test with loopback hosts.
EMULATOR_TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.([A-Za-z0-9_-]+)?")


def token_pattern(settings: "Settings") -> re.Pattern[str]:
    if settings.firebase_auth_emulator_host and settings.app_env in {"development", "test"}:
        return EMULATOR_TOKEN_PATTERN
    return TOKEN_PATTERN


@dataclass(frozen=True)
class Identity:
    uid: str


def verify_identity(token: str, firebase_app: object) -> Identity:
    from firebase_admin import auth
    from firebase_admin import exceptions as firebase_errors
    from google.auth.exceptions import GoogleAuthError
    from requests.exceptions import RequestException

    try:
        claims = auth.verify_id_token(token, app=firebase_app, check_revoked=True)
    except auth.CertificateFetchError:
        raise api_error(503, "auth_unavailable") from None
    except auth.ExpiredIdTokenError:
        raise api_error(401, "token_expired") from None
    except auth.RevokedIdTokenError:
        raise api_error(401, "token_revoked") from None
    except auth.UserDisabledError:
        raise api_error(403, "user_disabled") from None
    except (auth.InvalidIdTokenError, auth.UserNotFoundError):
        raise api_error(401, "invalid_token") from None
    except (firebase_errors.FirebaseError, GoogleAuthError, RequestException, ValueError):
        raise api_error(503, "auth_unavailable") from None

    uid = claims.get("uid")
    if (
        not isinstance(uid, str)
        or not 1 <= len(uid) <= 128
        or "/" in uid
        or uid in {".", ".."}
        or (uid.startswith("__") and uid.endswith("__"))
        or any(ord(character) < 32 or ord(character) == 127 for character in uid)
    ):
        raise api_error(401, "invalid_token")
    return Identity(uid)


async def require_identity(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Security(bearer)],
) -> Identity:
    from app.core.firebase import FirebaseInitializationError

    authorization = request.headers.getlist("authorization")
    if not authorization:
        raise api_error(401, "authentication_required")
    if len(authorization) != 1 or credentials is None:
        raise api_error(401, "invalid_token")
    token = credentials.credentials
    if len(token) > 8192 or not token_pattern(request.app.state.settings).fullmatch(token):
        raise api_error(401, "invalid_token")
    try:
        firebase_app = request.app.state.firebase.get_auth_app()
        with fail_after(request.app.state.settings.firebase_auth_timeout_seconds):
            return await to_thread.run_sync(verify_identity, token, firebase_app, abandon_on_cancel=True)
    except (FirebaseInitializationError, TimeoutError, ImportError):
        raise api_error(503, "auth_unavailable") from None


CurrentIdentity = Annotated[Identity, Depends(require_identity)]
