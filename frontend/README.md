# Mircha Bete frontend

React, TypeScript, and Vite rental discovery interface. The existing bilingual layout and renter flows are retained.

## Run locally

Start the API and PostgreSQL using `../database/README.md`, then run:

```sh
npm ci
npm run dev
```

The Vite proxy forwards `/api` and `/photos` to `http://localhost:8000`. Set `MIRCHA_API_TARGET` only when your local API runs elsewhere.

## Production API connection

Set `VITE_API_BASE_URL` to the public FastAPI service URL in the frontend host's build environment, for example `https://your-api-service.onrender.com`, then rebuild and redeploy. The frontend makes requests to `/api/v1/...` under that URL. Add the frontend origin to backend `CORS_ORIGINS`.

The frontend does not contain the Gemini API key. Gemini is called by FastAPI.

## Source display

The homes API returns one card per property or advert URL, an occurrence count, and the source URLs belonging to approved duplicate groups. The property detail view displays all returned source links. Rows without a public advert URL or capture date are retained in the database import audit and are excluded from listing comparisons.
