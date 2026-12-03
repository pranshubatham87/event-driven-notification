from uuid import uuid4

from app.modules.identity.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    hash_token,
    new_opaque_token,
    verify_password,
)


def test_password_hashing_is_one_way_and_verifiable() -> None:
    password = "correct horse battery staple"
    password_hash = hash_password(password)

    assert password_hash != password
    assert verify_password(password, password_hash)
    assert not verify_password("wrong password", password_hash)


def test_opaque_tokens_are_random_and_hashed() -> None:
    first = new_opaque_token()
    second = new_opaque_token()

    assert first != second
    assert hash_token(first) != first
    assert len(hash_token(first)) == 64


def test_access_token_contains_user_and_session_claims() -> None:
    user_id = uuid4()
    session_id = uuid4()

    token, jti, expires_at = create_access_token(user_id, session_id)
    payload = decode_access_token(token)

    assert payload["sub"] == str(user_id)
    assert payload["sid"] == str(session_id)
    assert payload["jti"] == jti
    assert expires_at > payload["iat"]
