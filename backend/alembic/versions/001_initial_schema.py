"""Initial relational schema for TeleGuard Enterprise.

Creates foundational tables:
1. roles
2. users
3. user_roles
4. customers
5. customer_predictions
6. audit_logs

Seeds standard roles idempotently: admin, analyst, viewer.

Revision ID: 001_initial_schema
Revises: None
Create Date: 2026-11-28 09:05:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# Revision identifiers, used by Alembic.
revision: str = "001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # --------------------------------------------------------------------------
    # 1. Table: roles
    # --------------------------------------------------------------------------
    op.create_table(
        "roles",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(length=32), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="pk_roles"),
    )
    op.create_index("ix_roles_name", "roles", ["name"], unique=True)

    # --------------------------------------------------------------------------
    # 2. Table: users
    # --------------------------------------------------------------------------
    op.create_table(
        "users",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("username", sa.String(length=64), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=True),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
    )
    op.create_index("ix_users_username", "users", ["username"], unique=True)
    op.create_index("ix_users_email", "users", ["email"], unique=True)

    # --------------------------------------------------------------------------
    # 3. Table: user_roles (Composite Association)
    # --------------------------------------------------------------------------
    op.create_table(
        "user_roles",
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("role_id", sa.Integer(), nullable=False),
        sa.Column(
            "assigned_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["role_id"],
            ["roles.id"],
            name="fk_user_roles_role_id_roles",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_user_roles_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("user_id", "role_id", name="pk_user_roles"),
    )

    # --------------------------------------------------------------------------
    # 4. Table: customers
    # --------------------------------------------------------------------------
    op.create_table(
        "customers",
        sa.Column("customer_id", sa.String(length=32), nullable=False),
        sa.Column("gender", sa.String(length=16), nullable=False),
        sa.Column("age", sa.Integer(), nullable=False),
        sa.Column("under_30", sa.String(length=8), nullable=False),
        sa.Column("senior_citizen", sa.String(length=8), nullable=False),
        sa.Column("married", sa.String(length=8), nullable=False),
        sa.Column("dependents", sa.String(length=8), nullable=False),
        sa.Column(
            "number_of_dependents",
            sa.Integer(),
            server_default="0",
            nullable=False,
        ),
        sa.Column("referred_a_friend", sa.String(length=8), nullable=False),
        sa.Column(
            "number_of_referrals",
            sa.Integer(),
            server_default="0",
            nullable=False,
        ),
        sa.Column("country", sa.String(length=64), nullable=True),
        sa.Column("state", sa.String(length=64), nullable=True),
        sa.Column("city", sa.String(length=64), nullable=True),
        sa.Column("zip_code", sa.String(length=16), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("population", sa.Integer(), nullable=True),
        sa.Column("quarter", sa.String(length=16), nullable=True),
        sa.Column("tenure_months", sa.Integer(), nullable=False),
        sa.Column(
            "offer",
            sa.String(length=32),
            server_default="No Offer",
            nullable=False,
        ),
        sa.Column("phone_service", sa.String(length=8), nullable=False),
        sa.Column(
            "avg_monthly_long_distance_charges",
            sa.Float(),
            server_default="0.0",
            nullable=False,
        ),
        sa.Column("multiple_lines", sa.String(length=8), nullable=False),
        sa.Column("internet_service", sa.String(length=8), nullable=False),
        sa.Column(
            "internet_type",
            sa.String(length=32),
            server_default="No Internet",
            nullable=False,
        ),
        sa.Column(
            "avg_monthly_gb_download",
            sa.Float(),
            server_default="0.0",
            nullable=False,
        ),
        sa.Column("online_security", sa.String(length=8), nullable=False),
        sa.Column("online_backup", sa.String(length=8), nullable=False),
        sa.Column("device_protection_plan", sa.String(length=8), nullable=False),
        sa.Column("premium_tech_support", sa.String(length=8), nullable=False),
        sa.Column("streaming_tv", sa.String(length=8), nullable=False),
        sa.Column("streaming_movies", sa.String(length=8), nullable=False),
        sa.Column("streaming_music", sa.String(length=8), nullable=False),
        sa.Column("unlimited_data", sa.String(length=8), nullable=False),
        sa.Column("contract", sa.String(length=32), nullable=False),
        sa.Column("paperless_billing", sa.String(length=8), nullable=False),
        sa.Column("payment_method", sa.String(length=32), nullable=False),
        sa.Column("monthly_charge", sa.Float(), nullable=False),
        sa.Column("total_charges", sa.Float(), nullable=True),
        sa.Column("total_refunds", sa.Float(), nullable=True),
        sa.Column("total_extra_data_charges", sa.Float(), nullable=True),
        sa.Column("total_long_distance_charges", sa.Float(), nullable=True),
        sa.Column("total_revenue", sa.Float(), nullable=True),
        sa.Column("satisfaction_score", sa.Integer(), nullable=True),
        sa.Column("customer_status", sa.String(length=32), nullable=True),
        sa.Column("churn_label", sa.String(length=8), nullable=True),
        sa.Column("churn_score", sa.Integer(), nullable=True),
        sa.Column("cltv", sa.Integer(), nullable=True),
        sa.Column("churn_category", sa.String(length=64), nullable=True),
        sa.Column("churn_reason", sa.String(length=255), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("customer_id", name="pk_customers"),
    )
    op.create_index("ix_customers_contract", "customers", ["contract"], unique=False)
    op.create_index("ix_customers_monthly_charge", "customers", ["monthly_charge"], unique=False)
    op.create_index("ix_customers_tenure_months", "customers", ["tenure_months"], unique=False)
    op.create_index("ix_customers_churn_label", "customers", ["churn_label"], unique=False)

    # --------------------------------------------------------------------------
    # 5. Table: customer_predictions
    # --------------------------------------------------------------------------
    op.create_table(
        "customer_predictions",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("customer_id", sa.String(length=32), nullable=False),
        sa.Column(
            "data_split",
            sa.String(length=16),
            server_default="inference",
            nullable=False,
        ),
        sa.Column("churn_probability", sa.Float(), nullable=False),
        sa.Column("predicted_churn", sa.SmallInteger(), nullable=False),
        sa.Column("risk_category", sa.String(length=16), nullable=False),
        sa.Column("retention_recommendations", sa.Text(), nullable=False),
        sa.Column(
            "predicted_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "churn_probability >= 0.0 AND churn_probability <= 1.0",
            name="chk_pred_churn_probability",
        ),
        sa.CheckConstraint(
            "predicted_churn IN (0, 1)",
            name="chk_pred_predicted_churn",
        ),
        sa.ForeignKeyConstraint(
            ["customer_id"],
            ["customers.customer_id"],
            name="fk_customer_predictions_customer_id_customers",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_customer_predictions"),
    )
    op.create_index(
        "ix_customer_predictions_customer_id",
        "customer_predictions",
        ["customer_id"],
        unique=False,
    )
    op.create_index(
        "ix_customer_predictions_risk_category",
        "customer_predictions",
        ["risk_category"],
        unique=False,
    )
    op.create_index(
        "idx_cust_pred_prob",
        "customer_predictions",
        ["churn_probability"],
        unique=False,
    )

    # --------------------------------------------------------------------------
    # 6. Table: audit_logs
    # --------------------------------------------------------------------------
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=True),
        sa.Column("username", sa.String(length=64), nullable=True),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("resource_type", sa.String(length=64), nullable=True),
        sa.Column("resource_id", sa.String(length=128), nullable=True),
        sa.Column("ip_address", sa.String(length=45), nullable=False),
        sa.Column("user_agent", sa.String(length=512), nullable=True),
        sa.Column(
            "details",
            sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql"),
            nullable=True,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_audit_logs_user_id_users",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_audit_logs"),
    )
    op.create_index("ix_audit_logs_user_id", "audit_logs", ["user_id"], unique=False)
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"], unique=False)
    op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"], unique=False)
    op.create_index(
        "idx_audit_logs_created_at_desc",
        "audit_logs",
        [sa.text("created_at DESC")],
        unique=False,
    )

    # --------------------------------------------------------------------------
    # 7. Idempotent Seed: Standard RBAC Roles
    # --------------------------------------------------------------------------
    bind = op.get_bind()
    dialect_name = bind.dialect.name if bind is not None else "postgresql"

    if dialect_name == "postgresql":
        op.execute(
            """
            INSERT INTO roles (name, description) VALUES
                ('admin', 'Enterprise system administrator with full configuration and user management rights'),
                ('analyst', 'Telecom business intelligence analyst with churn modeling and report export rights'),
                ('viewer', 'Standard stakeholder with read-only dashboard visibility')
            ON CONFLICT (name) DO NOTHING;
            """
        )
    else:
        roles_table = sa.table(
            "roles",
            sa.column("name", sa.String),
            sa.column("description", sa.String),
        )
        op.bulk_insert(
            roles_table,
            [
                {
                    "name": "admin",
                    "description": "Enterprise system administrator with full configuration and user management rights",
                },
                {
                    "name": "analyst",
                    "description": "Telecom business intelligence analyst with churn modeling and report export rights",
                },
                {
                    "name": "viewer",
                    "description": "Standard stakeholder with read-only dashboard visibility",
                },
            ],
        )


def downgrade() -> None:
    # Drop tables in reverse order of foreign key dependencies
    op.drop_table("audit_logs")
    op.drop_table("customer_predictions")
    op.drop_table("customers")
    op.drop_table("user_roles")
    op.drop_table("users")
    op.drop_table("roles")
