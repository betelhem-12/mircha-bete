# Rental assistant

The bottom-center button opens the rental assistant. Questions and up to 12
matching structured listing records are sent to Gemini. Answers include links
to the records used. Each question is handled independently.

The app supplies current listing data with each request. It does not train or
fine-tune the Gemini model. Prices are asking rents, and availability is unknown.

## Configure

1. Create a Gemini API key in [Google AI Studio](https://aistudio.google.com/).
2. Set `GEMINI_API_KEY` on the backend. Optionally set `GEMINI_MODEL` to a
   model available to your project. The default is `gemini-3.5-flash-lite`.
3. Install the backend requirements and restart the API. Rebuild the frontend
   with `npm run build` if serving the built site.

For Docker Compose, put the variables in `database/.env` and run
`docker compose up --build` from `database`. For Render, set the variables
on the backend service and redeploy it. The key is never needed in the frontend.
For the SQLite preview, set the environment variable in the terminal before
starting `work/preview_server.py`.

Free usage is subject to Google's model availability and quotas. Review
[current pricing](https://ai.google.dev/gemini-api/docs/pricing) and data-use
terms before enabling the service. Without a key the popup shows an unavailable
message.
