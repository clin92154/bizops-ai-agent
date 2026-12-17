from sqlalchemy import BigInteger, Boolean, ForeignKey, Identity, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from app.core.database import Base
from app.modules.analytics.models import Store


class User(Base):
    __tablename__ = "users"
    __table_args__ = {"schema": "identity"}
    user_id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, server_default="true")


class Role(Base):
    __tablename__ = "roles"
    __table_args__ = {"schema": "identity"}
    role_id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    role_name: Mapped[str] = mapped_column(String(50), unique=True)


class Permission(Base):
    __tablename__ = "permissions"
    __table_args__ = {"schema": "identity"}
    permission_id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    permission_name: Mapped[str] = mapped_column(String(80), unique=True)


class UserRole(Base):
    __tablename__ = "user_roles"
    __table_args__ = {"schema": "identity"}
    user_id: Mapped[int] = mapped_column(ForeignKey("identity.users.user_id"), primary_key=True)
    role_id: Mapped[int] = mapped_column(ForeignKey("identity.roles.role_id"), primary_key=True)


class RolePermission(Base):
    __tablename__ = "role_permissions"
    __table_args__ = {"schema": "identity"}
    role_id: Mapped[int] = mapped_column(ForeignKey("identity.roles.role_id"), primary_key=True)
    permission_id: Mapped[int] = mapped_column(ForeignKey("identity.permissions.permission_id"), primary_key=True)


class UserStoreAccess(Base):
    __tablename__ = "user_store_access"
    __table_args__ = {"schema": "identity"}
    user_id: Mapped[int] = mapped_column(ForeignKey("identity.users.user_id"), primary_key=True)
    store_id: Mapped[int] = mapped_column(ForeignKey(Store.__table__.c.store_id), primary_key=True)
