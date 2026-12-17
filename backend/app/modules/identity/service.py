from app.core.errors import unauthorized
from app.security.password import verify_password, dummy_hash
from app.security.jwt import issue_token
from .schemas import TokenResponse


class AuthService:
    def __init__(self, repository, settings):
        self.repository = repository
        self.settings = settings

    def login(self, email: str, password: str) -> TokenResponse:
        credential = self.repository.credential(email.strip().lower())
        encoded = credential.password_hash if credential else dummy_hash()
        valid = verify_password(password, encoded)
        if not credential or not valid or not credential.is_active:
            raise unauthorized()
        return TokenResponse(access_token=issue_token(credential.user_id, self.settings),
                             expires_in=self.settings.access_token_minutes * 60)
