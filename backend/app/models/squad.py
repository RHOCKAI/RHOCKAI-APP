"""SQLAlchemy models for social Squad Challenges."""

from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from app.core.database import Base


class SquadChallenge(Base):
    __tablename__ = "squad_challenges"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(16), unique=True, nullable=False, index=True)
    creator_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title = Column(String(120), nullable=False)
    exercise_type = Column(String(64), nullable=False)
    duration_days = Column(Integer, nullable=False, default=7)
    target_reps = Column(Integer, nullable=False, default=100)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)

    creator = relationship("User")
    participants = relationship(
        "SquadChallengeParticipant",
        back_populates="challenge",
        cascade="all, delete-orphan",
    )


class SquadChallengeParticipant(Base):
    __tablename__ = "squad_challenge_participants"
    __table_args__ = (
        UniqueConstraint("challenge_id", "user_id", name="uq_squad_challenge_user"),
    )

    id = Column(Integer, primary_key=True, index=True)
    challenge_id = Column(
        Integer,
        ForeignKey("squad_challenges.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    total_reps = Column(Integer, nullable=False, default=0)
    best_accuracy = Column(Float, nullable=False, default=0.0)
    joined_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    challenge = relationship("SquadChallenge", back_populates="participants")
    user = relationship("User")
