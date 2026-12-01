import uuid

import jwt
import pytest

from hive.core.security import (
    create_access_token,
    create_device_token,
    decode_access_token,
)


def test_device_token_is_persistent_and_versioned():
    device_id = str(uuid.uuid4())
    organization_id = str(uuid.uuid4())
    token, expires_in = create_device_token(device_id, organization_id, 3)
    claims = decode_access_token(token)
    assert expires_in == 0
    assert "exp" not in claims
    assert claims["type"] == "device"
    assert claims["sub"] == device_id
    assert claims["organization_id"] == organization_id
    assert claims["token_version"] == 3


def test_staff_token_still_expires():
    token, expires_in = create_access_token(str(uuid.uuid4()))
    assert expires_in > 0
    claims = decode_access_token(token)
    assert claims["type"] == "access"
    assert "exp" in claims


def test_expired_legacy_token_is_not_accepted():
    token, _ = create_access_token(
        str(uuid.uuid4()),
        {"type": "device"},
        expires_in_minutes=-1,
    )
    with pytest.raises(jwt.ExpiredSignatureError):
        decode_access_token(token)
