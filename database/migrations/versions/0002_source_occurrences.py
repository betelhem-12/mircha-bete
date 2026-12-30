from alembic import op


revision = "0002_source_occurrences"
down_revision = "0001_schema"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("ALTER TABLE listings ADD COLUMN IF NOT EXISTS sub_city text")
    op.execute("ALTER TABLE listings ADD COLUMN IF NOT EXISTS floor integer")
    op.execute("ALTER TABLE listings ADD COLUMN IF NOT EXISTS bathrooms smallint")
    op.execute("ALTER TABLE listings ADD COLUMN IF NOT EXISTS description text")
    op.execute("ALTER TABLE listings ADD COLUMN IF NOT EXISTS photo_url text")
    op.execute("ALTER TABLE listings DROP CONSTRAINT IF EXISTS listings_property_type_check")
    op.execute("""
        ALTER TABLE listings ADD CONSTRAINT listings_property_type_check
        CHECK (property_type IN ('house', 'apartment', 'condominium'))
    """)
    op.execute("""
        CREATE TABLE IF NOT EXISTS listing_import_occurrences (
          id bigserial PRIMARY KEY,
          dataset_version text NOT NULL,
          row_number integer NOT NULL CHECK (row_number > 0),
          source_code text NOT NULL REFERENCES sources(code),
          source_url text,
          listing_id uuid REFERENCES listings(id),
          source_website text,
          mention_status text NOT NULL CHECK (mention_status IN
            ('imported','duplicate_url','missing_source_url','invalid_source_url','review')),
          captured_at timestamptz,
          payload jsonb NOT NULL,
          UNIQUE (dataset_version, row_number)
        )
    """)
    op.execute("CREATE INDEX IF NOT EXISTS import_occurrences_listing_idx ON listing_import_occurrences(listing_id)")
    op.execute("""
        CREATE OR REPLACE VIEW comparable_listings AS
        SELECT c.* FROM current_listings c
        WHERE c.review_status = 'eligible' AND c.price_period = 'monthly'
          AND c.currency IS NOT NULL AND c.price_amount IS NOT NULL
          AND c.area IS NOT NULL AND c.bedrooms IS NOT NULL AND c.property_type IS NOT NULL
          AND NOT EXISTS (
            SELECT 1 FROM duplicate_decisions d
            WHERE d.candidate_id = c.id AND d.decision = 'duplicate'
          )
    """)


def downgrade():
    op.execute("DROP TABLE IF EXISTS listing_import_occurrences")
    op.execute("ALTER TABLE listings DROP COLUMN IF EXISTS sub_city")
    op.execute("ALTER TABLE listings DROP CONSTRAINT IF EXISTS listings_property_type_check")
    op.execute("""
        ALTER TABLE listings ADD CONSTRAINT listings_property_type_check
        CHECK (property_type IN ('house', 'apartment'))
    """)
