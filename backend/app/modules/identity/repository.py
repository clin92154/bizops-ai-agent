from dataclasses import dataclass
from sqlalchemy import select
from sqlalchemy.orm import Session
from .models import User, Role, UserRole, Permission, RolePermission, UserStoreAccess
from .schemas import Principal


@dataclass(frozen=True)
class Credential:
    user_id: int
    password_hash: str
    is_active: bool


class IdentityRepository:
    def __init__(self, engine):
        self.engine = engine

    def credential(self, email: str) -> Credential | None:
        with Session(self.engine) as db:
            user = db.scalar(select(User).where(User.email == email))
            return Credential(user.user_id, user.password_hash, user.is_active) if user else None

    def principal(self, user_id: int) -> Principal | None:
        with Session(self.engine) as db:
            # Fresh DB-derived scope; do not trust request body or JWT role claims.
            user = db.get(User, user_id)
            if user is None or not user.is_active:
                return None
            roles = db.scalars(select(Role.role_name).join(UserRole, UserRole.role_id == Role.role_id)
                               .where(UserRole.user_id == user_id)).all()
            perms = db.scalars(select(Permission.permission_name).join(RolePermission)
                               .join(UserRole, UserRole.role_id == RolePermission.role_id)
                               .where(UserRole.user_id == user_id).distinct()).all()
            stores = db.scalars(select(UserStoreAccess.store_id)
                                .where(UserStoreAccess.user_id == user_id)).all()
            return Principal(user_id=user_id, email=user.email, roles=sorted(roles),
                             permissions=sorted(perms), allowed_stores=sorted(stores))
