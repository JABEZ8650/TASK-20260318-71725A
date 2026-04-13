from fastapi import FastAPI, Request, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
import uuid
import logging
from app.core.config import settings
from app.api.v1.api import api_router
from app.core import exceptions

# Configure stdout application logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize FastAPI App
app = FastAPI(title="Med Ops Platform API")

# Setup Global Exception Handlers explicitly mapped to standardize formats
app.add_exception_handler(Exception, exceptions.global_exception_handler)
app.add_exception_handler(HTTPException, exceptions.custom_http_exception_handler)
app.add_exception_handler(RequestValidationError, exceptions.validation_exception_handler)

@app.on_event("startup")
async def startup_event():
    # Enforce standard SQLAlchemy table creations natively executing engine.
    from app.database.session import engine
    from app.database.base import Base
    async with engine.begin() as conn:
         await conn.run_sync(Base.metadata.create_all)
         
    # Inject PostgreSQL immutability DB constraints 
    from app.database.session import AsyncSessionLocal
    from app.database.triggers import enforce_audit_immutability
    from app.database.seed import seed_initial_data
    async with AsyncSessionLocal() as db:
        await enforce_audit_immutability(db)
        # Seed default admin user
        await seed_initial_data(db)

@app.middleware("http")
async def log_requests(request: Request, call_next):
    """
    Guarantees every request generates an isolatable unique token tracing its trajectory through the API.
    """
    request_id = str(uuid.uuid4())
    logger.info(f"Incoming request {request.method} {request.url} - req_id={request_id}")
    
    response = await call_next(request)
    
    logger.info(f"Completed request {request.method} {request.url} - status={response.status_code} - req_id={request_id}")
    # Inject correlation token for operational debugging
    response.headers["X-Request-ID"] = request_id
    
    return response

# Standard mounting of API endpoints
app.include_router(api_router, prefix=settings.API_V1_STR)

@app.get("/health")
async def health_check():
    return {"status": "ok"}
