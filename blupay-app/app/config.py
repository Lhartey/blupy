import os
from dotenv import load_dotenv
from pydantic import BaseModel

# Load environment variables from .env
load_dotenv()

class Settings(BaseModel):
    app_name: str = os.getenv("APP_NAME", "BluPay API")
    app_env: str = os.getenv("APP_ENV", "development")
    app_host: str = os.getenv("APP_HOST", "0.0.0.0")
    app_port: int = int(os.getenv("APP_PORT", 8000))

    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./blupay.db")

    redis_host: str = os.getenv("REDIS_HOST", "localhost")
    redis_port: int = int(os.getenv("REDIS_PORT", 6379))
    redis_db: int = int(os.getenv("REDIS_DB", 0))

    blupay_api_key: str = os.getenv("BLUPAY_API_KEY", "")
    blupay_api_secret: str = os.getenv("BLUPAY_API_SECRET", "")
    blupay_merchant_id: str = os.getenv("BLUPAY_MERCHANT_ID", "YOUR_MERCHANT_ID")
    blupay_api_base_url: str = os.getenv("BLUPAY_API_BASE_URL", "https://sandbox.blupaygh.com/api")

settings = Settings()
