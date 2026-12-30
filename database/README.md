# Mircha Bete database and API

## Listing photos and repeated adverts

The included `listing_enrichment.json` records public listing-page preview photos
and descriptions. Downloaded photos are in `frontend/public/listing-photos`.
Some sources do not provide a usable photo. Those listings retain the
unavailable-photo label.

The Docker startup applies enrichment and groups matching adverts. Matching
uses a shared property reference, matching photo, or an identical detailed
description alongside compatible property details. A grouped card retains
each source URL, price and recorded occurrence count. Matching is provisional
and should be confirmed with the source. Similar bedroom counts and areas
alone do not establish that two adverts describe the same home.

To refresh public listing metadata from the supplied links, run
`python -m app.enrich_listings` from the database directory in the repository.
Rebuild the frontend and restart the API afterward.

FastAPI serves the renter interface from PostgreSQL. The database keeps source adverts, source occurrences, and reviewed duplicate decisions. Rent statistics are calculated from eligible monthly listings on the backend.

## Supplied listing snapshot

`data/additional_listings.json` contains 232 input rows from Jiji, Real.et, BetDelala, Live Ethio, Lembosa, and Your Delala Property. The importer stores one listing per verified advert URL and an audit row for every input row. When the same URL appears more than once, the property appears once and its card shows the number of mentions. Property detail pages list every available advert URL in an approved duplicate group.

The file has 37 rows without an advert URL and 32 rows without a capture date. These rows remain in `listing_import_occurrences` with their reason and supplied fields. They do not contribute to rent comparisons. No posted date is inferred from the capture date. Missing bedrooms or area values stay unknown and are excluded from comparisons that need those fields.

Only a duplicate decision explicitly set to `duplicate` is collapsed. A `candidate` is still counted until reviewed. Matching area, type, bedrooms, and price alone do not prove that two homes are the same.

## Run locally


Start the database and API:

```sh
docker compose up --build
```

This applies Alembic migrations, loads the existing reviewed seed, imports the supplied snapshot idempotently, and starts FastAPI at `http://localhost:8000`.

Start the existing React interface in another terminal:

```sh
cd ../frontend
npm install
npm run dev
```

Vite proxies `/api` and `/photos` to `http://localhost:8000`. API documentation is at `http://localhost:8000/docs`.

## Render configuration

Deploy `database` as the FastAPI service and `frontend` as the React static site. Set these backend environment variables in Render:

- `DATABASE_URL`: PostgreSQL connection string.
- `CORS_ORIGINS`: comma-separated frontend origins, including `https://mircha-bete-cassiopia.onrender.com`.


## API behavior

- Benchmarks use the median and 25th–75th percentile range, with ETB and USD kept separate.
- Results require five eligible unique listings. The API returns `not_enough_data` below that threshold and does not broaden the selected area.
- Trends require five eligible listings in each period.
- `GET /api/v1/homes` returns a single card per approved property group, with `advert_count` and all source references under `adverts`.
- `GET /api/v1/sources/status` reports source freshness, stored listings, input mentions, and rows missing a public advert URL.

The source data describes public advertised asking prices. It does not establish signed lease prices or a legal valuation.
