import logging
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.database.models import User, Organization, UserRole
from app.core.security import get_password_hash
from app.core.security import sensitive_lookup_hash
from app.services.org_tenancy import ensure_baseline_permissions, ensure_canonical_roles_for_org

logger = logging.getLogger(__name__)

async def seed_initial_data(db: AsyncSession) -> None:
    # 1. Create Default Organization
    org_name = "Default Organization"
    result = await db.execute(select(Organization).where(Organization.name == org_name))
    org = result.scalar_one_or_none()

    if not org:
        org = Organization(name=org_name, organization_code="DEFAULT_ORG")
        db.add(org)
        await db.flush()
        logger.info("Created default organization: %s", org_name)

    perms = await ensure_baseline_permissions(db)
    created_roles = await ensure_canonical_roles_for_org(db, org.id, perms)
    admin_role = created_roles["administrator"]

    # 4. Create Admin User
    admin_email = "admin@example.com"
    admin_password = "AdminPassword123!"

    result = await db.execute(
        select(User).where(User.email_lookup_hash == sensitive_lookup_hash(admin_email))
    )
    admin_user = result.scalar_one_or_none()

    if not admin_user:
        admin_user = User(
            username="admin",
            email=admin_email,
            hashed_password=get_password_hash(admin_password),
            organization_id=org.id,
            is_active=True,
        )
        db.add(admin_user)
        await db.flush()
        logger.info("Created default admin user: %s", admin_email)
    else:
        logger.info("Admin user already exists. Skipping seeding.")

    # Ensure admin role is always bound to admin user (idempotent)
    admin_role_link_res = await db.execute(
        select(UserRole).where(
            UserRole.user_id == admin_user.id,
            UserRole.role_id == admin_role.id,
            UserRole.organization_id == org.id,
        )
    )
    if not admin_role_link_res.scalar_one_or_none():
        user_role = UserRole(
            user_id=admin_user.id,
            role_id=admin_role.id,
            organization_id=org.id,
        )
        db.add(user_role)
        logger.info("Bound admin role to admin user.")

    await db.commit()
