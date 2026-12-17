from fastapi import Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.core.config import Settings, get_settings
from app.core.database import get_engine
from app.core.errors import unauthorized
from app.security.jwt import verify_token
from .repository import IdentityRepository
from .service import AuthService
from .schemas import Principal

bearer = HTTPBearer(auto_error=False)


def get_identity_repository():
    return IdentityRepository(get_engine("identity"))


def get_auth_service(repo=Depends(get_identity_repository), settings: Settings = Depends(get_settings)):
    return AuthService(repo, settings)


def get_current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
                     repo=Depends(get_identity_repository),
                     settings: Settings = Depends(get_settings)) -> Principal:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise unauthorized()
    user_id = verify_token(credentials.credentials, settings)
    principal = repo.principal(user_id)
    if principal is None:
        raise unauthorized()
    return principal
