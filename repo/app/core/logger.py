import logging
import uuid
import time
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
import json

class RequestLoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request_id = str(uuid.uuid4())
        request.state.request_id = request_id
        
        start_time = time.time()
        try:
            response = await call_next(request)
            status_code = response.status_code
            return_response = response
        except Exception as e:
            status_code = 500
            raise e
        finally:
            process_time = time.time() - start_time
            log_data = {
                "request_id": request_id,
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "method": request.method,
                "endpoint": request.url.path,
                "status": status_code,
                "process_time_ms": round(process_time * 1000, 2)
            }
            # Directly print JSON to stdout so Docker captures it uniformly
            print(json.dumps(log_data))
            
        if 'return_response' in locals():
            return_response.headers["X-Request-ID"] = request_id
            return return_response
