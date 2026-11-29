"""Customer profile and CustomerPrediction models reflecting dataset and inference schemas."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import List, Optional
import uuid

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base


class Customer(Base):
    """Customer profile record covering all raw dataset attributes and ML features."""

    __tablename__ = "customers"

    # Primary customer identifier (e.g. "7590-VHVEG")
    customer_id: Mapped[str] = mapped_column(String(32), primary_key=True)

    # Demographic & Household Features (Model Features)
    gender: Mapped[str] = mapped_column(String(16), nullable=False)
    age: Mapped[int] = mapped_column(Integer, nullable=False)
    under_30: Mapped[str] = mapped_column(String(8), nullable=False)
    senior_citizen: Mapped[str] = mapped_column(String(8), nullable=False)
    married: Mapped[str] = mapped_column(String(8), nullable=False)
    dependents: Mapped[str] = mapped_column(String(8), nullable=False)
    number_of_dependents: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    referred_a_friend: Mapped[str] = mapped_column(String(8), nullable=False)
    number_of_referrals: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Geographic Attributes (Raw CSV)
    country: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    state: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    city: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    zip_code: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    population: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    quarter: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)

    # Account, Contract & Services (Model Features)
    tenure_months: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    offer: Mapped[str] = mapped_column(String(32), default="No Offer", nullable=False)
    phone_service: Mapped[str] = mapped_column(String(8), nullable=False)
    avg_monthly_long_distance_charges: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    multiple_lines: Mapped[str] = mapped_column(String(8), nullable=False)
    internet_service: Mapped[str] = mapped_column(String(8), nullable=False)
    internet_type: Mapped[str] = mapped_column(String(32), default="No Internet", nullable=False)
    avg_monthly_gb_download: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    online_security: Mapped[str] = mapped_column(String(8), nullable=False)
    online_backup: Mapped[str] = mapped_column(String(8), nullable=False)
    device_protection_plan: Mapped[str] = mapped_column(String(8), nullable=False)
    premium_tech_support: Mapped[str] = mapped_column(String(8), nullable=False)
    streaming_tv: Mapped[str] = mapped_column(String(8), nullable=False)
    streaming_movies: Mapped[str] = mapped_column(String(8), nullable=False)
    streaming_music: Mapped[str] = mapped_column(String(8), nullable=False)
    unlimited_data: Mapped[str] = mapped_column(String(8), nullable=False)
    contract: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    paperless_billing: Mapped[str] = mapped_column(String(8), nullable=False)
    payment_method: Mapped[str] = mapped_column(String(32), nullable=False)
    monthly_charge: Mapped[float] = mapped_column(Float, nullable=False, index=True)

    # Financial & Outcome Metrics (Raw CSV)
    total_charges: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    total_refunds: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    total_extra_data_charges: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    total_long_distance_charges: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    total_revenue: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    satisfaction_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    customer_status: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    churn_label: Mapped[Optional[str]] = mapped_column(String(8), nullable=True, index=True)
    churn_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    cltv: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    churn_category: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    churn_reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    # Timestamps
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    # Relationship to prediction history
    predictions: Mapped[List["CustomerPrediction"]] = relationship(
        back_populates="customer",
        cascade="all, delete-orphan",
    )


class CustomerPrediction(Base):
    """Historical or batch churn prediction snapshot for a customer."""

    __tablename__ = "customer_predictions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    customer_id: Mapped[str] = mapped_column(
        String(32),
        ForeignKey("customers.customer_id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    data_split: Mapped[str] = mapped_column(String(16), default="inference", nullable=False)
    churn_probability: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_churn: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    risk_category: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    retention_recommendations: Mapped[str] = mapped_column(Text, nullable=False)
    predicted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    customer: Mapped["Customer"] = relationship(back_populates="predictions")

    __table_args__ = (
        CheckConstraint(
            "churn_probability >= 0.0 AND churn_probability <= 1.0",
            name="chk_pred_churn_probability",
        ),
        CheckConstraint(
            "predicted_churn IN (0, 1)",
            name="chk_pred_predicted_churn",
        ),
        Index("idx_cust_pred_prob", "churn_probability"),
    )
