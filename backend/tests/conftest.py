"""
Test fixtures — shared across all backend test modules.

Uses an in-memory SQLite database so no real PostgreSQL instance is needed.
"""

import os
from datetime import datetime, timedelta, timezone

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("SECRET_KEY", "test-secret-key-for-pytest-only")
os.environ["DATABASE_URL"] = "sqlite:///:memory:"

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core.database import Base, SessionLocal, get_db
from app.core.security import create_access_token, get_password_hash
from app.models.user import User, FitnessLevel

# ---------------------------------------------------------------------------
# In-memory SQLite test database
# ---------------------------------------------------------------------------

TEST_DB_ENGINE = SessionLocal.kw["bind"]


@pytest.fixture(scope="function")
def db():
    """Create a fresh DB for each test, then tear it down."""
    Base.metadata.create_all(bind=TEST_DB_ENGINE)
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(bind=TEST_DB_ENGINE)


@pytest.fixture(scope="function")
def client(db):
    """TestClient with the DB dependency overridden to the test DB."""
    def override_get_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# Helper fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="function")
def test_user(db):
    """Create and persist a test user with an active 7-day trial."""
    user = User(
        email="testuser@example.com",
        hashed_password=get_password_hash("TestPass1234"),
        full_name="Test User",
        fitness_level=FitnessLevel.beginner,
        trial_ends_at=datetime.now(timezone.utc) + timedelta(days=7),
        is_active=True,
        is_verified=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@pytest.fixture(scope="function")
def auth_headers(test_user):
    """Return Authorization headers with a valid JWT for test_user."""
    token = create_access_token(data={"sub": test_user.email})
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="function")
def free_user_headers(db):
    """Return Authorization headers for an expired-trial free user."""
    free_user = User(
        email="freeuser@example.com",
        hashed_password=get_password_hash("FreePass1234"),
        full_name="Free User",
        fitness_level=FitnessLevel.beginner,
        is_premium=False,
        trial_ends_at=datetime.now(timezone.utc) - timedelta(days=1),
        is_active=True,
        is_verified=True,
    )
    db.add(free_user)
    db.commit()
    db.refresh(free_user)
    token = create_access_token(data={"sub": free_user.email})
    return {"Authorization": f"Bearer {token}"}
