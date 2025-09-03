import redis.asyncio as redis
from config import settings

# Create async Redis client connection.
# For a production app, it's better to manage the connection lifecycle
# using FastAPI's lifespan events.
redis_client = redis.Redis(
    host=settings.redis_host,
    port=settings.redis_port,
    db=0,
    decode_responses=True
)
async def test_redis_connection():
    """
    Tests the connection to Redis.
    Note: This is now an async function.
    """
    try:
        await redis_client.ping()
        print("✅ Redis connection successful")
    except redis.exceptions.ConnectionError as e:
        print(f"❌ Redis connection failed: {e}")

# In your main application file (e.g., main.py), you should manage the
# connection lifecycle to ensure connections are closed gracefully.
#
# from fastapi import FastAPI
# from .utils.redis_cache import redis_client
#
# app = FastAPI()
# @app.on_event("shutdown")
# async def shutdown_event():
#     await redis_client.aclose()
