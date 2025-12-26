from alembic import op
import sqlalchemy as sa

revision = "0001_init"
down_revision = None
branch_labels = None
depends_on = None

def upgrade():
    op.create_table(
        "users",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("username", sa.String(80), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.text("true")),
    )
    op.create_index("ix_users_username", "users", ["username"], unique=True)

    op.create_table(
        "hotels",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("city", sa.String(120), nullable=False),
        sa.Column("country", sa.String(120), nullable=False),
    )
    op.create_index("ix_hotels_city_country", "hotels", ["city", "country"])

    op.create_table(
        "rooms",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("hotel_id", sa.Integer, sa.ForeignKey("hotels.id", ondelete="CASCADE"), nullable=False),
        sa.Column("room_type", sa.String(80), nullable=False),
        sa.Column("capacity", sa.Integer, nullable=False),
        sa.Column("nightly_price_eur", sa.Numeric(10, 2), nullable=False),
        sa.Column("inventory", sa.Integer, nullable=False, server_default="1"),
    )
    op.create_index("ix_rooms_hotel_type", "rooms", ["hotel_id", "room_type"])

    op.create_table(
        "reservations",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.String(80), nullable=False),
        sa.Column("hotel_id", sa.Integer, sa.ForeignKey("hotels.id"), nullable=False),
        sa.Column("room_id", sa.Integer, sa.ForeignKey("rooms.id"), nullable=False),
        sa.Column("check_in", sa.Date, nullable=False),
        sa.Column("check_out", sa.Date, nullable=False),
        sa.Column("guests", sa.Integer, nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="CONFIRMED"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_res_user", "reservations", ["user_id"])
    op.create_index("ix_res_dates", "reservations", ["hotel_id", "room_id", "check_in", "check_out"])

def downgrade():
    op.drop_index("ix_res_dates", table_name="reservations")
    op.drop_index("ix_res_user", table_name="reservations")
    op.drop_table("reservations")

    op.drop_index("ix_rooms_hotel_type", table_name="rooms")
    op.drop_table("rooms")

    op.drop_index("ix_hotels_city_country", table_name="hotels")
    op.drop_table("hotels")

    op.drop_index("ix_users_username", table_name="users")
    op.drop_table("users")
