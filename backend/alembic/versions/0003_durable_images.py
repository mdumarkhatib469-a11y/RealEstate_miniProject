"""Database-backed uploaded photos, independent of ephemeral web disks."""
from alembic import op
import sqlalchemy as sa

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("property_images", sa.Column("image_data", sa.LargeBinary(), nullable=True))


def downgrade():
    op.drop_column("property_images", "image_data")
