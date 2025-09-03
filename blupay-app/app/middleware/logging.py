import time
import uuid
import logging
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from app.logging_config import request_id_var

logger = logging.getLogger(__name__)


class LoggingMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        # Set a unique request ID for each request
        request_id = str(uuid.uuid4())
        request_id_var.set(request_id)

        start_time = time.time()
        logger.info(f"Request started: {request.method} {request.url.path}")

        response = await call_next(request)

        process_time = time.time() - start_time
        logger.info(f"Request finished: {response.status_code} in {process_time:.4f}s")
        return response