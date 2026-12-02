"""API authentication and role-based authorization."""

import secrets

from enum import Enum
from typing import Annotated

from fastapi import Depends, HTTPException, Security
from fastapi.security import APIKeyHeader

from citymind.api.config import load_api_security_config


class APIRole(str, Enum):
    VIEWER = "viewer"
    OPERATOR = "operator"


api_key_header = APIKeyHeader(
    name="X-API-Key",
    scheme_name="CityMindAPIKey",
    auto_error=False,
)


def authenticate(
    api_key: Annotated[
        str | None,
        Security(api_key_header),
    ],
) -> APIRole:

    try:
        config = load_api_security_config()

    except ValueError:
        raise HTTPException(
            status_code=503,
            detail="API security unavailable",
        ) from None

    if (
        not api_key
        or len(api_key) > 256
        or not api_key.isascii()
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid API credentials",
            headers={"WWW-Authenticate": "APIKey"},
        )

    operator_match = secrets.compare_digest(
        api_key,
        config.operator_key,
    )

    viewer_match = secrets.compare_digest(
        api_key,
        config.viewer_key,
    )

    if operator_match:
        return APIRole.OPERATOR

    if viewer_match:
        return APIRole.VIEWER

    raise HTTPException(
        status_code=401,
        detail="Invalid API credentials",
        headers={"WWW-Authenticate": "APIKey"},
    )


def require_operator(
    role: Annotated[
        APIRole,
        Depends(authenticate),
    ],
) -> APIRole:

    if role != APIRole.OPERATOR:
        raise HTTPException(
            status_code=403,
            detail="Operator permission required",
        )

    return role
