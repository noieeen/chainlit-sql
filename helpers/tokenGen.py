import os
from datetime import datetime, timedelta, timezone

import jwt
from dotenv import load_dotenv

# Load .env so CHAINLIT_AUTH_SECRET is available when running this file directly
load_dotenv()

def get_auth_secret() -> str:
    secret = os.getenv("CHAINLIT_AUTH_SECRET")
    if not secret or not isinstance(secret, str):
        raise RuntimeError(
            "CHAINLIT_AUTH_SECRET is missing or invalid. "
            "Set it in your environment or a .env file, e.g.\n"
            "  CHAINLIT_AUTH_SECRET=superlongrandomsecret"
        )
    if len(secret) < 32:
        # Not required, but strongly recommended
        raise RuntimeError("CHAINLIT_AUTH_SECRET should be at least 32 characters for HS256.")
    return secret

def create_jwt(identifier: str, metadata: dict) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "identifier": identifier,
        "metadata": metadata or {},
        "iat": now,
        "nbf": now,
        "exp": now + timedelta(days=15),  # 15 days
    }
    secret = get_auth_secret()
    # PyJWT >= 2.x returns a str; this call requires a str/bytes secret
    return jwt.encode(payload, secret, algorithm="HS256")

if __name__ == "__main__":
    token = create_jwt("admin", {"name": "admin"})
    print(token)