from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
import logging

logger = logging.getLogger("triggers")

async def enforce_audit_immutability(db: AsyncSession):
    """
    Executes raw PostgreSQL payload natively stripping UPDATE and DELETE
    capabilities physically from the audit_logs table itself.
    This protects the ledger entirely decoupled from standard Python runtime.
    """
    try:
        # Create immutable deletion block rule
        await db.execute(text("""
            CREATE OR REPLACE RULE no_delete_audit_logs 
            AS ON DELETE TO audit_logs 
            DO INSTEAD NOTHING;
        """))
        
        # Create immutable modification block rule
        await db.execute(text("""
            CREATE OR REPLACE RULE no_update_audit_logs 
            AS ON UPDATE TO audit_logs 
            DO INSTEAD NOTHING;
        """))
        
        await db.commit()
        return True
    except Exception as e:
        logger.warning(f"Failed to apply DB-layer immutability triggers (likely already exist): {str(e)}")
        await db.rollback()
        return False
