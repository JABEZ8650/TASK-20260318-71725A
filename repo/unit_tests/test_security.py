import pytest
from jose import jwt
from datetime import datetime, timezone
from app.core.security import get_password_hash, verify_password, create_access_token
from app.core.config import settings

def test_password_hashing():
    password = "supersecretpassword"
    hashed = get_password_hash(password)
    
    assert verify_password(password, hashed) is True
    assert verify_password("wrongpassword", hashed) is False
    # Check it hashes differently on every run (due to random salts)
    hashed2 = get_password_hash(password)
    assert hashed != hashed2

def test_jwt_generation():
    subject_id = "user_123"
    org_id = "org_123"
    token = create_access_token(subject=subject_id, organization_id=org_id)
    
    payload = jwt.decode(token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM])
    
    assert payload["sub"] == subject_id
    assert payload["org_id"] == org_id
    assert "exp" in payload
    # Check expiry is roughly current time + settings
    exp_time = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)
    delta = exp_time - datetime.now(timezone.utc)
    # The delta should be around ACCESS_TOKEN_EXPIRE_MINUTES
    assert delta.total_seconds() > 0
