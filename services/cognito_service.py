"""Authentication service integrating Amazon Cognito with local PBKDF2 fallback."""

from __future__ import annotations

import base64
import hashlib
import hmac
import logging
from typing import Any

from werkzeug.security import check_password_hash, generate_password_hash

from config import Config
from models.db import execute, query_one

try:
    import boto3  # type: ignore
except ImportError:
    boto3 = None

logger = logging.getLogger("stylelane.cognito")

ALLOWED_ROLES = {"customer", "admin", "manager", "vendor"}


def _secret_hash(username: str) -> str | None:
    if not Config.COGNITO_CLIENT_SECRET:
        return None
    msg = username + Config.COGNITO_CLIENT_ID
    dig = hmac.new(
        Config.COGNITO_CLIENT_SECRET.encode("utf-8"),
        msg.encode("utf-8"),
        hashlib.sha256,
    ).digest()
    return base64.b64encode(dig).decode("utf-8")


def _cognito_enabled() -> bool:
    return bool(
        Config.USE_AWS_COGNITO
        and Config.COGNITO_USER_POOL_ID
        and Config.COGNITO_CLIENT_ID
        and boto3 is not None
    )


def register_user(
    full_name: str, email: str, password: str, role: str = "customer"
) -> tuple[dict[str, Any] | None, str | None]:
    """Register a user via Cognito (if enabled) and persist in local/RDS database."""
    normalized_email = email.strip().lower()
    normalized_role = role.strip().lower() if role in ALLOWED_ROLES else "customer"

    if query_one("SELECT id FROM users WHERE email = ?", (normalized_email,)):
        return None, "An account with this email already exists."

    cognito_sub = None
    auth_provider = "local"

    if _cognito_enabled():
        try:
            client = boto3.client("cognito-idp", region_name=Config.AWS_REGION)
            params: dict[str, Any] = {
                "ClientId": Config.COGNITO_CLIENT_ID,
                "Username": normalized_email,
                "Password": password,
                "UserAttributes": [
                    {"Name": "email", "Value": normalized_email},
                    {"Name": "name", "Value": full_name.strip()},
                    {"Name": "custom:role", "Value": normalized_role},
                ],
            }
            sec_hash = _secret_hash(normalized_email)
            if sec_hash:
                params["SecretHash"] = sec_hash
            resp = client.sign_up(**params)
            cognito_sub = resp.get("UserSub")
            auth_provider = "cognito"
        except Exception as exc:
            logger.warning("Cognito sign_up fallback to local auth: %s", exc)

    user_id = execute(
        """
        INSERT INTO users (full_name, email, password_hash, role, auth_provider, cognito_sub, is_active)
        VALUES (?, ?, ?, ?, ?, ?, 1)
        """,
        (
            full_name.strip(),
            normalized_email,
            generate_password_hash(password),
            normalized_role,
            auth_provider,
            cognito_sub,
        ),
    )

    user = query_one(
        "SELECT id, full_name, email, role, auth_provider, is_active FROM users WHERE id = ?",
        (user_id,),
    )
    return user, None


def authenticate_user(email: str, password: str) -> tuple[dict[str, Any] | None, str | None]:
    """Authenticate a user via Amazon Cognito (if enabled) or local password hash."""
    normalized_email = email.strip().lower()
    user = query_one("SELECT * FROM users WHERE email = ?", (normalized_email,))

    if _cognito_enabled():
        try:
            client = boto3.client("cognito-idp", region_name=Config.AWS_REGION)
            auth_params = {"USERNAME": normalized_email, "PASSWORD": password}
            sec_hash = _secret_hash(normalized_email)
            if sec_hash:
                auth_params["SECRET_HASH"] = sec_hash
            client.initiate_auth(
                ClientId=Config.COGNITO_CLIENT_ID,
                AuthFlow="USER_PASSWORD_AUTH",
                AuthParameters=auth_params,
            )
            if user and user["is_active"]:
                return _sanitize_user(user), None
        except Exception as exc:
            logger.info("Cognito auth did not authenticate %s, trying local fallback: %s", normalized_email, exc)

    if not user:
        return None, "Invalid email or password."
    if not user["is_active"]:
        return None, "This account has been deactivated by an administrator."
    if not check_password_hash(user["password_hash"], password):
        return None, "Invalid email or password."
    return _sanitize_user(user), None


def _sanitize_user(user: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": user["id"],
        "full_name": user["full_name"],
        "email": user["email"],
        "role": user["role"],
        "auth_provider": user["auth_provider"],
        "is_active": bool(user["is_active"]),
    }


def get_cognito_status() -> dict[str, Any]:
    """Return authentication provider status for cloud telemetry."""
    if _cognito_enabled():
        return {
            "backend": "Amazon Cognito",
            "mode": "cloud",
            "user_pool_id": Config.COGNITO_USER_POOL_ID,
        }
    return {
        "backend": "Local Secure Session (Cognito Fallback)",
        "mode": "local",
        "user_pool_id": Config.COGNITO_USER_POOL_ID or "local://stylelane-user-pool",
    }
