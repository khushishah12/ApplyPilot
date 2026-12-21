"""Live Neon PostgreSQL persistence and constraint tests (runs when RUN_LIVE_NEON_TESTS=1)."""

import os
from uuid import uuid4

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError

from app.core.config import get_settings
from app.core.database import get_session_factory
from app.core.security import hash_password
from app.models.resume import Resume
from app.models.user import User

RUN_LIVE = os.getenv("RUN_LIVE_NEON_TESTS") == "1"


@pytest.mark.skipif(not RUN_LIVE, reason="Set RUN_LIVE_NEON_TESTS=1 with real Neon .env to run live DB tests.")
def test_live_neon_connection_and_three_slot_constraint() -> None:
    get_settings.cache_clear()
    SessionLocal = get_session_factory()
    db = SessionLocal()
    test_email = f"neon-test-{uuid4()}@example.com"

    try:
        assert db.scalar(text("SELECT 1")) == 1

        user = User(
            email=test_email,
            hashed_password=hash_password("TestPass123"),
            full_name="Neon Integration User",
        )
        db.add(user)
        db.commit()
        db.refresh(user)

        for slot in (1, 2, 3):
            db.add(
                Resume(
                    user_id=user.id,
                    slot_number=slot,
                    title=f"Live Slot {slot}",
                    is_active=True,
                )
            )
        db.commit()

        # PostgreSQL CHECK constraint rejects slot 4
        db.add(
            Resume(
                user_id=user.id,
                slot_number=4,
                title="Invalid Slot 4",
                is_active=True,
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()

        # Clean up test user (cascades resumes)
        persisted_user = db.scalar(select(User).where(User.id == user.id))
        if persisted_user is not None:
            db.delete(persisted_user)
            db.commit()
    finally:
        db.close()
