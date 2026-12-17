from datetime import datetime, timedelta, timezone
import jwt
from app.core.config import Settings
from app.core.errors import unauthorized


def issue_token(user_id: int, settings: Settings) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": str(user_id), "iss": settings.jwt_issuer,
                       "aud": settings.jwt_audience, "iat": now,
                       "exp": now + timedelta(minutes=settings.access_token_minutes)},
                      settings.jwt_secret.get_secret_value(), algorithm="HS256")


def verify_token(token: str, settings: Settings) -> int:
    try:
        claims = jwt.decode(token, settings.jwt_secret.get_secret_value(), algorithms=["HS256"],
                            issuer=settings.jwt_issuer, audience=settings.jwt_audience,
                            options={"require": ["sub", "iss", "aud", "iat", "exp"]})
        sub = claims["sub"]
        if not isinstance(sub, str) or not sub.isascii() or not sub.isdigit() or len(sub) > 19:
            raise ValueError("Invalid subject")
        user_id = int(sub)
        if not 0 < user_id <= 9223372036854775807:
            raise ValueError("Invalid subject")
        return user_id
    except (jwt.PyJWTError, ValueError, TypeError):
        raise unauthorized() from None
