from __future__ import annotations

import base64
import json
from typing import Annotated

import jwt
from fastapi import Header, HTTPException

from .config import get_settings


def _decode_unverified_sub(token: str) -> str | None:
    try:
        payload_segment = token.split(".")[1]
        payload_segment += "=" * (-len(payload_segment) % 4)
        payload = json.loads(base64.urlsafe_b64decode(payload_segment.encode("utf-8")))
        return payload.get("sub")
    except Exception:
        return None


def get_user_id(
    authorization: Annotated[str | None, Header()] = None,
    x_demo_user: Annotated[str | None, Header(alias="X-Demo-User")] = None,
) -> str:
    settings = get_settings()
    demo_auth_enabled = settings.environment == "development" or settings.allow_demo_auth

    if x_demo_user and demo_auth_enabled:
        return x_demo_user

    if not authorization:
        if demo_auth_enabled:
            return "demo-user"
        raise HTTPException(status_code=401, detail="Missing Authorization header")

    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(status_code=401, detail="Use Bearer token authentication")

    if settings.supabase_jwt_secret:
        try:
            payload = jwt.decode(
                token,
                settings.supabase_jwt_secret,
                algorithms=["HS256"],
                audience="authenticated",
                options={"verify_aud": False},
            )
            return payload["sub"]
        except Exception as exc:
            raise HTTPException(status_code=401, detail="Invalid auth token") from exc

    if settings.environment == "development":
        return _decode_unverified_sub(token) or "demo-user"

    raise HTTPException(status_code=503, detail="Token verification is not configured")
