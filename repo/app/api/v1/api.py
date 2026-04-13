from fastapi import APIRouter
from app.api.v1 import auth, organizations, rbac, ops, workflows, attachments, audits, analytics, exports, imports

api_router = APIRouter()
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(organizations.router, prefix="/organizations", tags=["organizations"])
api_router.include_router(rbac.router, prefix="/rbac", tags=["rbac"])
api_router.include_router(ops.router, prefix="/ops", tags=["ops"])
api_router.include_router(workflows.router, prefix="/workflows", tags=["workflows"])
api_router.include_router(attachments.router, prefix="/attachments", tags=["attachments"])
api_router.include_router(audits.router, prefix="/audits", tags=["audits"])
api_router.include_router(analytics.router, prefix="/analytics", tags=["analytics"])
api_router.include_router(exports.router, prefix="/exports", tags=["exports"])
api_router.include_router(imports.router, prefix="/imports", tags=["imports"])
