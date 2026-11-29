"""User repository for database-backed user management, RBAC, and admin bootstrapping."""

from __future__ import annotations

from datetime import datetime, timezone
import logging
from typing import Any, Dict, List, Optional, Tuple, Union
import uuid

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, joinedload

from app.config import settings
from app.models.user import Role, User, UserRole

logger = logging.getLogger("teleguard.repository.user")


class DuplicateUserError(ValueError):
    """Raised when attempting to create a user with a duplicate username or email."""
    pass


class UserRepository:
    """Encapsulates database operations for User and Role entities."""

    def __init__(self, session: Session) -> None:
        self.session = session

    def get_by_id(self, user_id: Union[uuid.UUID, str]) -> Optional[User]:
        """Fetch a single user by primary UUID, eagerly loading role associations."""
        if isinstance(user_id, str):
            try:
                user_id = uuid.UUID(user_id)
            except ValueError:
                return None
        stmt = (
            select(User)
            .options(joinedload(User.role_associations).joinedload(UserRole.role))
            .where(User.id == user_id)
        )
        return self.session.execute(stmt).unique().scalar_one_or_none()

    def get_by_username(self, username: str) -> Optional[User]:
        """Fetch a single user by username (case-sensitive exact match)."""
        if not username:
            return None
        stmt = (
            select(User)
            .options(joinedload(User.role_associations).joinedload(UserRole.role))
            .where(User.username == username.strip())
        )
        return self.session.execute(stmt).unique().scalar_one_or_none()

    def get_by_email(self, email: str) -> Optional[User]:
        """Fetch a single user by normalized email address."""
        if not email:
            return None
        stmt = (
            select(User)
            .options(joinedload(User.role_associations).joinedload(UserRole.role))
            .where(User.email == email.strip().lower())
        )
        return self.session.execute(stmt).unique().scalar_one_or_none()

    def get_all_users(self) -> List[User]:
        """Fetch all registered users sorted by creation timestamp."""
        stmt = (
            select(User)
            .options(joinedload(User.role_associations).joinedload(UserRole.role))
            .order_by(User.created_at.asc())
        )
        return list(self.session.execute(stmt).unique().scalars().all())

    def get_user_roles(self, user_or_id: Union[User, uuid.UUID, str]) -> List[str]:
        """Return list of role names assigned to a user."""
        if isinstance(user_or_id, User):
            user = user_or_id
        else:
            user = self.get_by_id(user_or_id)
        if not user or not user.role_associations:
            return ["viewer"]
        roles = [assoc.role.name for assoc in user.role_associations if assoc.role]
        return roles if roles else ["viewer"]

    def _ensure_role(self, role_name: str) -> Role:
        """Find or create a Role record by name."""
        stmt = select(Role).where(Role.name == role_name.strip().lower())
        role = self.session.execute(stmt).scalar_one_or_none()
        if role is None:
            role = Role(name=role_name.strip().lower())
            self.session.add(role)
            self.session.flush()
        return role

    def create_user(
        self,
        username: str,
        password_hash: str,
        email: Optional[str] = None,
        is_active: bool = True,
        role_names: Optional[List[str]] = None,
    ) -> User:
        """Create and persist a new user with associated roles."""
        clean_username = username.strip()
        if self.get_by_username(clean_username) is not None:
            raise DuplicateUserError(f"User with username '{clean_username}' already exists.")

        clean_email = email.strip().lower() if email else None
        if clean_email and self.get_by_email(clean_email) is not None:
            raise DuplicateUserError(f"User with email '{clean_email}' already exists.")

        user = User(
            username=clean_username,
            email=clean_email,
            password_hash=password_hash,
            is_active=is_active,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        self.session.add(user)
        self.session.flush()

        assigned_roles = role_names if role_names else ["viewer"]
        for r_name in assigned_roles:
            role = self._ensure_role(r_name)
            assoc = UserRole(
                user_id=user.id,
                role_id=role.id,
                assigned_at=datetime.now(timezone.utc),
            )
            self.session.add(assoc)

        self.session.commit()
        return self.get_by_id(user.id)  # Refresh with eager-loaded relationships

    def update_user(
        self,
        user_id: Union[uuid.UUID, str],
        email: Optional[str] = None,
        password_hash: Optional[str] = None,
        is_active: Optional[bool] = None,
    ) -> Optional[User]:
        """Update existing user properties."""
        user = self.get_by_id(user_id)
        if not user:
            return None

        if email is not None:
            clean_email = email.strip().lower() if email else None
            if clean_email:
                existing = self.get_by_email(clean_email)
                if existing and existing.id != user.id:
                    raise DuplicateUserError(f"Email '{clean_email}' is already in use by another account.")
            user.email = clean_email

        if password_hash is not None:
            user.password_hash = password_hash

        if is_active is not None:
            user.is_active = is_active

        user.updated_at = datetime.now(timezone.utc)
        self.session.commit()
        return self.get_by_id(user.id)

    def activate_user(self, user_id: Union[uuid.UUID, str]) -> Optional[User]:
        """Activate a user account."""
        return self.update_user(user_id, is_active=True)

    def deactivate_user(self, user_id: Union[uuid.UUID, str]) -> Optional[User]:
        """Deactivate a user account."""
        return self.update_user(user_id, is_active=False)

    def update_last_login(self, user_id: Union[uuid.UUID, str]) -> Optional[User]:
        """Record current UTC timestamp for last login."""
        user = self.get_by_id(user_id)
        if not user:
            return None
        user.last_login_at = datetime.now(timezone.utc)
        self.session.commit()
        return user

    def assign_roles(self, user_id: Union[uuid.UUID, str], role_names: List[str]) -> User:
        """Replace all existing role associations for a user with the specified role names."""
        user = self.get_by_id(user_id)
        if not user:
            raise ValueError(f"User '{user_id}' does not exist.")

        # Clear existing collection in session memory and database
        user.role_associations.clear()
        self.session.flush()

        # Add new associations
        for r_name in role_names:
            role = self._ensure_role(r_name)
            assoc = UserRole(
                user_id=user.id,
                role_id=role.id,
                assigned_at=datetime.now(timezone.utc),
            )
            user.role_associations.append(assoc)

        user.updated_at = datetime.now(timezone.utc)
        self.session.commit()
        return self.get_by_id(user.id)

    def bootstrap_admin(
        self,
        admin_username: Optional[str] = None,
        admin_password: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Idempotently bootstrap a single initial administrator account without demo accounts.

        Safety Rules:
        - Validates that admin credentials are provided via settings or arguments.
        - Enforces strong password requirements (minimum 12 characters).
        - Never silently overwrites an existing admin password.
        - Never seeds demo credentials ('analyst', 'viewer').
        - Uses PBKDF2-HMAC-SHA256 with cryptographically secure random salt.
        - Never prints or logs credentials.
        """
        from app.auth import hash_password

        admin_name = (settings.ADMIN_USERNAME if admin_username is None else admin_username).strip()
        admin_pwd = (settings.ADMIN_PASSWORD if admin_password is None else admin_password).strip()

        if not admin_name:
            raise ValueError("ADMIN_USERNAME configuration is missing or empty.")
        if not admin_pwd or len(admin_pwd) < 12:
            raise ValueError(
                "ADMIN_PASSWORD configuration is missing or does not meet strength requirements (min 12 characters)."
            )

        # 1. Ensure 'admin' role exists
        admin_role = self._ensure_role("admin")
        self.session.commit()

        # 2. Check existing admin
        existing_admin = self.get_by_username(admin_name)
        if existing_admin is not None:
            # Verify active status
            if not existing_admin.is_active:
                existing_admin.is_active = True
                self.session.flush()

            # Verify admin role assignment
            roles = self.get_user_roles(existing_admin)
            if "admin" not in roles:
                assoc = UserRole(
                    user_id=existing_admin.id,
                    role_id=admin_role.id,
                    assigned_at=datetime.now(timezone.utc),
                )
                self.session.add(assoc)
                self.session.flush()

            self.session.commit()
            logger.info("Administrator account '%s' already exists; preserved credentials and verified roles.", admin_name)
            return {
                "created": False,
                "username": admin_name,
                "is_active": existing_admin.is_active,
                "roles": self.get_user_roles(existing_admin),
            }

        # 3. Create new administrator account
        pwd_hash = hash_password(admin_pwd)
        self.create_user(
            username=admin_name,
            password_hash=pwd_hash,
            is_active=True,
            role_names=["admin"],
        )
        logger.info("SECURITY EVENT: Bootstrapped initial administrator account '%s'.", admin_name)

        return {
            "created": True,
            "username": admin_name,
            "is_active": True,
            "roles": ["admin"],
        }

    def bootstrap_initial_users(
        self,
        admin_username: Optional[str] = None,
        admin_password: Optional[str] = None,
        environment: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Idempotently bootstrap administrator and standard development roles.

        Safety Rules:
        - Never silently overwrite an existing admin password.
        - Never seed demo credentials ('analyst', 'viewer') in production.
        """
        from app.auth import hash_password

        # 1. Ensure standard roles exist
        for role_name in ["admin", "analyst", "viewer"]:
            self._ensure_role(role_name)
        self.session.commit()

        # 2. Check / Create Administrator
        admin_name = admin_username or settings.ADMIN_USERNAME
        admin_pwd = admin_password or settings.ADMIN_PASSWORD
        env = (environment or settings.ENVIRONMENT).lower()

        existing_admin = self.get_by_username(admin_name)
        admin_created = False
        if existing_admin is None:
            self.create_user(
                username=admin_name,
                password_hash=hash_password(admin_pwd),
                is_active=True,
                role_names=["admin"],
            )
            admin_created = True
            logger.info("SECURITY EVENT: Bootstrapped initial administrator account '%s'.", admin_name)
        else:
            logger.info("Administrator account '%s' already exists; preserving existing credentials.", admin_name)

        # 3. Development / Staging Demo Credentials (NEVER in production)
        demo_created = []
        if env != "production":
            demo_accounts = [
                ("analyst", "analyst123", ["analyst"]),
                ("viewer", "viewer123", ["viewer"]),
            ]
            for u_name, u_pwd, u_roles in demo_accounts:
                if self.get_by_username(u_name) is None:
                    self.create_user(
                        username=u_name,
                        password_hash=hash_password(u_pwd),
                        is_active=True,
                        role_names=u_roles,
                    )
                    demo_created.append(u_name)
                    logger.info("Seeded non-production account '%s'.", u_name)
        else:
            logger.info("Production environment detected: Skipping seeding of demo accounts.")

        return {
            "admin_created": admin_created,
            "admin_username": admin_name,
            "demo_created": demo_created,
            "environment": env,
        }
