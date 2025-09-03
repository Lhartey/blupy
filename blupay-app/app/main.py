from contextlib import asynccontextmanager
from fastapi import FastAPI
import logging
from logging.config import dictConfig

from app.routes import withdraw, transactions
from app.database import engine, Base
from app.utils.redis_cache import redis_client, test_redis_connection
from app.services.polling_service import scheduler
from app.logging_config import LOGGING_CONFIG
from app.middleware.logging import LoggingMiddleware

# Apply logging configuration
dictConfig(LOGGING_CONFIG)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # --- Startup ---
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await test_redis_connection()

    print("Starting background polling service...")
    scheduler.start()
    print("🚀 Application startup complete.")

    yield

    # --- Shutdown ---
    print("Shutting down background polling service...")
    scheduler.shutdown()

    print("Closing Redis connection...")
    await redis_client.aclose()
    print("Redis connection closed.")


app = FastAPI(
    title="BluPay Withdrawal + Transaction Monitoring System",
    lifespan=lifespan
)

app.add_middleware(LoggingMiddleware)

app.include_router(withdraw.router, prefix="/api/v1")
app.include_router(transactions.router, prefix="/api/v1")
