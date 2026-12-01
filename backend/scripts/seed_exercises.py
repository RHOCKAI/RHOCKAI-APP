"""CLI script to seed default exercises into the configured database."""

from app.core.database import Base, SessionLocal, engine
from app.services.exercise_seed import ensure_default_exercises
import app.models  # noqa: F401


def main() -> None:
    Base.metadata.create_all(bind=engine, checkfirst=True)
    db = SessionLocal()
    try:
        added = ensure_default_exercises(db)
        print(f"Exercise seed complete. Added {added} exercises.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
