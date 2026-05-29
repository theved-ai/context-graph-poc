from __future__ import annotations

from datetime import datetime

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Index, Integer, Numeric, String, Text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class DecisionTraceRow(Base):
    __tablename__ = "decision_trace"

    issue_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    schema_version: Mapped[str] = mapped_column(String(120), nullable=False)
    trajectory_type_code: Mapped[str] = mapped_column(String(8), nullable=False, index=True)
    input_state: Mapped[dict] = mapped_column(JSONB, nullable=False)
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    opened_by_login: Mapped[str] = mapped_column(String(120), nullable=False)
    opened_by_role: Mapped[str] = mapped_column(String(20), nullable=False)

    events: Mapped[list["EventRow"]] = relationship(back_populates="trace", cascade="all, delete-orphan")
    linked_prs: Mapped[list["LinkedPrRow"]] = relationship(back_populates="trace", cascade="all, delete-orphan")
    outcome: Mapped["OutcomeRow"] = relationship(back_populates="trace", cascade="all, delete-orphan", uselist=False)
    mentions: Mapped[list["MentionEventRow"]] = relationship(back_populates="trace", cascade="all, delete-orphan")


class EventRow(Base):
    __tablename__ = "event"

    trace_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("decision_trace.issue_id", ondelete="CASCADE"), primary_key=True)
    event_index: Mapped[int] = mapped_column(Integer, primary_key=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    actor_login: Mapped[str] = mapped_column(String(120), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(20), nullable=False)
    action_type: Mapped[str] = mapped_column(String(30), nullable=False)
    target_kind: Mapped[str | None] = mapped_column(String(20), nullable=True)
    target_value: Mapped[str | None] = mapped_column(String(255), nullable=True)
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict)

    trace: Mapped[DecisionTraceRow] = relationship(back_populates="events")

    __table_args__ = (
        Index("ix_event_payload_gin", "payload", postgresql_using="gin"),
        Index("ix_event_action_type", "action_type"),
    )


class LinkedPrRow(Base):
    __tablename__ = "linked_pr"

    trace_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("decision_trace.issue_id", ondelete="CASCADE"), primary_key=True)
    pr_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    opened_by_login: Mapped[str] = mapped_column(String(120), nullable=False)
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    files_touched: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, default=list)
    merged: Mapped[bool] = mapped_column(Boolean, nullable=False)
    merged_by_login: Mapped[str | None] = mapped_column(String(120), nullable=True)
    merged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    closes_via_link_phrase: Mapped[str | None] = mapped_column(String(40), nullable=True)
    review_history: Mapped[list] = mapped_column(JSONB, nullable=False, default=list)

    trace: Mapped[DecisionTraceRow] = relationship(back_populates="linked_prs")


class OutcomeRow(Base):
    __tablename__ = "outcome"

    trace_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("decision_trace.issue_id", ondelete="CASCADE"), primary_key=True)
    closure_type: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    state_reason: Mapped[str | None] = mapped_column(String(40), nullable=True)
    closed_by_login: Mapped[str] = mapped_column(String(120), nullable=False)
    closed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    time_to_close_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    reopen_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    trace: Mapped[DecisionTraceRow] = relationship(back_populates="outcome")


class MentionEventRow(Base):
    __tablename__ = "mention_event_record"

    trace_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("decision_trace.issue_id", ondelete="CASCADE"), primary_key=True)
    event_index: Mapped[int] = mapped_column(Integer, primary_key=True)
    placement: Mapped[str] = mapped_column(String(20), nullable=False, index=True)
    mentioner_login: Mapped[str | None] = mapped_column(String(120), nullable=True)
    mentioned_login: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    mentioned_role: Mapped[str] = mapped_column(String(20), nullable=False)
    decisive_signal: Mapped[float] = mapped_column(Numeric(5, 4), nullable=False, default=0)
    state_at_mention: Mapped[dict] = mapped_column(JSONB, nullable=False)
    post_mention_action_indices: Mapped[list[int]] = mapped_column(ARRAY(Integer), nullable=False, default=list)

    trace: Mapped[DecisionTraceRow] = relationship(back_populates="mentions")
