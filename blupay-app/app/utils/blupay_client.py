import asyncio
import time
import json
import httpx
from app.config import settings
from app.utils.redis_cache import redis_client

TOKEN_CACHE_KEY = "blupay:token"

class BluPayClient:
    def __init__(self):
        self.base = (
            settings.blupay_api_base_url.rstrip("/") if settings.blupay_api_base_url else None
        )
        self.api_key = settings.blupay_api_key
        self.merchant_id = settings.blupay_merchant_id
        self._lock = asyncio.Lock()

    async def _get_cached_token(self):
        data = await redis_client.get(TOKEN_CACHE_KEY)
        if not data:
            return None
        try:
            obj = json.loads(data)
            if time.time() < obj.get("expires_at", 0):
                return obj.get("token")
        except (json.JSONDecodeError, TypeError, KeyError):
            return None
        return None

    async def _set_cached_token(self, token, ttl=1800):
        obj = {"token": token, "expires_at": time.time() + ttl}
        await redis_client.set(TOKEN_CACHE_KEY, json.dumps(obj), ex=ttl)

    async def login(self):
        # BluPay login using email/password is optional in test mode; if api_key exists we can skip
        # This implementation assumes api_key + merchant_id are set and uses them for merchant endpoints.
        # If you need login flow, implement POST /auth/login/{partner} and cache token similar to above.
        if not (self.api_key and self.merchant_id):
            raise RuntimeError("BLUPAY_API_KEY and BLUPAY_MERCHANT_ID must be set in .env for BluPay operations")
        return True

    async def create_transaction(self, txn_id: str, amount: float, customer: dict, processor: str = "mtn"):
        # POST /transactions
        if not self.base:
            # Mock behavior for local testing
            return {"status": "success", "message": "mock", "data": {"transactionStatus": "pending", "transactionReference": f"MOCK-{txn_id}"}}

        headers = {
            "X-API-KEY": self.api_key,
            "X-MERCHANT-ID": self.merchant_id,
            "X-IDEMPOTENCY-KEY": txn_id,
            "Content-Type": "application/json"
        }
        body = {
            "merchantId": self.merchant_id,
            "amount": f"{amount:.2f}",
            "customer": customer,
            "processor": processor,
            "currency": "GHS",
            "description": "Sandbox deposit"
        }
        async with httpx.AsyncClient() as client:
            r = await client.post(f"{self.base}/transactions", json=body, headers=headers, timeout=30)
            r.raise_for_status()
            return r.json()

    async def cashout(self, txn_id: str, amount: float, mobile_number: str, name: str, processor: str = "mtn"):
        # POST /transactions/cashout
        if not self.base:
            return {"status": "success", "message": "mock-cashout", "data": {"registeredTranx": [{"transactionReference": f"CASH-{txn_id}"}]}}

        headers = {
            "X-API-KEY": self.api_key,
            "X-MERCHANT-ID": self.merchant_id,
            "X-IDEMPOTENCY-KEY": txn_id,
            "Content-Type": "application/json"
        }
        body = {
            "customers": [{"mobileNumber": mobile_number, "name": name, "email": ""}], # The API expects customer details in this array.
            "amount": f"{amount:.2f}",
            "processor": processor,
            "description": "Sandbox payout",
            "currency": "GHS"
        }
        async with httpx.AsyncClient() as client:
            r = await client.post(f"{self.base}/transactions/cashout", json=body, headers=headers, timeout=30)
            r.raise_for_status()
            return r.json()

    async def get_transaction_status(self, transaction_ref: str):
        # GET /transactions/:transactionRef
        if not self.base:
            # mock fetch
            return {"status": "success", "data": {"transactionStatus": "pending", "transactionReference": transaction_ref}}

        headers = {
            "X-API-KEY": self.api_key,
            "X-MERCHANT-ID": self.merchant_id,
            "Content-Type": "application/json"
        }
        async with httpx.AsyncClient() as client:
            r = await client.get(f"{self.base}/transactions/{transaction_ref}", headers=headers, timeout=20)
            r.raise_for_status()
            return r.json()


# Create a singleton instance for the rest of the application to use.
blupay_client = BluPayClient()