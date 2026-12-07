# ZNB Gallery deployment guide

This guide prepares the application for deployment. It does not deploy the service or create provider accounts.

## Frontend on Vercel

1. Import the GitHub repository and select branch `feature/znb-foundation-hardening` while preparing the deployment preview.
2. Set the Vercel project Root Directory to `frontend`.
3. Framework preset: Vite. Build command: `npm run build`. Output directory: `dist`.
4. Add environment variable `VITE_API_BASE_URL` with the public HTTPS base URL of the deployed backend, without a trailing slash.
5. For manual payments, optionally configure `VITE_BANK_NAME`, `VITE_BANK_ACCOUNT_NUMBER`, `VITE_BANK_ACCOUNT_NAME`, and `VITE_QRIS_IMAGE_URL`. These are public customer-facing details, not secrets. Configure `VITE_STORE_WHATSAPP` using the international number format without `+` or punctuation.
6. Redeploy after changing environment variables.
6. Confirm the frontend requests the backend URL, not `localhost`.

The `frontend/vercel.json` file provides the SPA fallback for client-side routes. Never put Midtrans Server Key, Biteship API key, webhook secrets, JWT secrets, or database credentials in `VITE_*` variables.

## Backend container

The `backend/Dockerfile` builds a FastAPI container listening on the platform-provided `PORT` (default 8080). It deliberately does not run database migrations automatically at each web-instance startup.

Required environment variables:
- `APP_ENV=production`: enables production safeguards.
- `AUTO_CREATE_TABLES=false`: production schema is managed only by Alembic release migrations.
- `DATABASE_URL`: persistent PostgreSQL connection string using `postgresql+psycopg://` for production.
- `AUTO_CREATE_TABLES=false`.
- `ADMIN_USERNAME`, `ADMIN_PASSWORD_HASH`, and a cryptographically random `JWT_SECRET_KEY` of at least 32 characters.
- `CORS_ORIGINS`: exact HTTPS frontend origin(s); production rejects wildcard origins.
- `CORS_ORIGINS`: exact frontend HTTPS origin(s), comma-separated; do not use wildcard origins with credentials.
- Midtrans and Biteship secrets only after the store has completed provider onboarding.

Build from the `backend/` directory. Configure the hosting platform to expose port 8080 and use a persistent managed PostgreSQL database. SQLite in the container filesystem is not a production database because instance files are not durable or shared between instances.

## Database migration

Run migrations as a one-off release/deployment job using the same image and `DATABASE_URL` as the web service:

```bash
alembic upgrade head
```

Run this from the container working directory `/app`. Take a database backup before production migrations and verify the resulting Alembic revision. Do not run migrations concurrently from every web instance.

## Admin credentials

Generate the password hash in a trusted local environment:

```bash
cd backend
python scripts/generate_admin_hash.py
```

Set the printed hash as the hosting secret `ADMIN_PASSWORD_HASH`. Store the admin username and JWT secret in the hosting secret manager. Never commit real credentials or `.env` files.

## CORS and frontend URL

Set `CORS_ORIGINS` to the exact Vercel production domain, for example `https://your-store-domain.example`. Add a preview domain only if it is intentionally used. If a custom domain is connected later, include its exact HTTPS origin.

## Provider activation checklist

- Midtrans: merchant account approved, desired payment channels activated, server key stored only in backend secrets, notification URL configured as `/api/payments/midtrans/notification`, and sandbox payment verified.
- Biteship: pickup contact/address/postal code set, parcel dimensions and weight verified, API key stored only in backend secrets, Order API activated if required, webhook secret configured, and test shipment verified.
- COD: confirm destination serviceability and settlement terms with the courier; do not promise COD in unsupported areas.

## Go-live gate

Do not accept real customer payments until:
- persistent PostgreSQL is configured and backup/restore has been tested;
- HTTPS is enabled on frontend and backend;
- production secrets and exact CORS origins are configured;
- Alembic migrations have been run successfully;
- admin and customer registration/login flows have been tested;
- checkout, payment webhook signatures, shipping quotes, booking, COD and cancellation/refund flows have passed provider sandbox tests;
- monitoring, error logs, customer support ownership, and incident response are in place.
