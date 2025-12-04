from app.security.password import hash_password, verify_password


def test_hash_and_verify_password():
    plain = "StrongPass123!"
    hashed = hash_password(plain)

    assert hashed != plain
    assert verify_password(plain, hashed)
    assert verify_password(plain.lower(), hashed) is False
