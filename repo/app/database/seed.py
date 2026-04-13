import logging
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from app.database.models import User, Organization, Role, UserRole
from app.core.security import get_password_hash

logger = logging.getLogger(__name__)

async def seed_initial_data(db: AsyncSession) -> None:
    # 1. Create Default Organization
    org_name = "Default Organization"
    result = await db.execute(select(Organization).where(Organization.name == org_name))
    org = result.scalar_one_or_none()
    
    if not org:
        org = Organization(name=org_name)
        db.add(org)
        await db.flush()
        logger.info(f"Created default organization: {org_name}")

    # 2. Create Admin Role
    role_name = "Admin"
    result = await db.execute(
        select(Role).where(Role.name == role_name, Role.organization_id == org.id)
    )
    admin_role = result.scalar_one_or_none()
    if not admin_role:
        admin_role = Role(name=role_name, description="System Administrator", organization_id=org.id)
        db.add(admin_role)
        await db.flush()
        logger.info(f"Created default role: {role_name}")

    # 3. Create Admin User
    admin_email = "admin@example.com"
    admin_password = "AdminPassword123!"
    
    result = await db.execute(select(User).where(User.email == admin_email))
    admin_user = result.scalar_one_or_none()
    
    if not admin_user:
        admin_user = User(
            username="admin",
            email=admin_email,
            hashed_password=get_password_hash(admin_password),
            organization_id=org.id,
            is_active=True
        )
        db.add(admin_user)
        await db.flush()
        logger.info(f"Created default admin user: {admin_email}")
        
        # Bind role to user
        user_role = UserRole(
            user_id=admin_user.id,
            role_id=admin_role.id,
            organization_id=org.id
        )
        db.add(user_role)
        await db.commit()
        logger.info("Bound admin role to admin user.")
    else:
        logger.info("Admin user already exists. Skipping seeding.")
