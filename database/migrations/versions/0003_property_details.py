from alembic import op

revision = "0003_property_details"
down_revision = "0002_source_occurrences"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("ALTER TABLE listings ADD COLUMN IF NOT EXISTS latitude double precision CHECK (latitude BETWEEN -90 AND 90)")
    op.execute("ALTER TABLE listings ADD COLUMN IF NOT EXISTS longitude double precision CHECK (longitude BETWEEN -180 AND 180)")
    op.execute("ALTER TABLE listings ADD COLUMN IF NOT EXISTS availability text CHECK (availability IN ('available','closed','unconfirmed'))")


def downgrade():
    op.execute("ALTER TABLE listings DROP COLUMN IF EXISTS availability")
    op.execute("ALTER TABLE listings DROP COLUMN IF EXISTS longitude")
    op.execute("ALTER TABLE listings DROP COLUMN IF EXISTS latitude")
