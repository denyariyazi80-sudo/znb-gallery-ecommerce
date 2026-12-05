# Backend Admin Authentication

The backend protects product creation, update, and deletion with a signed JWT bearer token. Public product listing and product detail remain readable by storefront visitors.

## Required environment variables

Set these values in the backend runtime environment. Never commit real credentials.

- `ADMIN_USERNAME`: unique admin login name.
- `ADMIN_PASSWORD_HASH`: Argon2 password hash generated with `python scripts/generate_admin_hash.py`.
- `JWT_SECRET_KEY`: long, random signing secret generated and stored by the hosting provider.
- `JWT_EXPIRE_MINUTES`: token lifetime in minutes (default: 60).
- `DATABASE_URL`: database connection URL.
- `CORS_ORIGINS`: comma-separated exact frontend origins.

## Generate the password hash

From the `backend` directory, install dependencies and run:

```bash
pip install -r requirements.txt
python scripts/generate_admin_hash.py
```

The script prompts for a password without echoing it and requires at least 12 characters. Put the printed hash into the backend environment secret named `ADMIN_PASSWORD_HASH`. Do not put the plaintext password or generated hash in source control.

Generate `JWT_SECRET_KEY` using a cryptographically secure random generator, for example:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Store the output only in the backend environment settings.

## API flow

1. Send JSON to `POST /api/auth/login`:

   ```json
   {"username":"your-admin-user","password":"your-admin-password"}
   ```

2. The response contains `access_token`, `token_type`, and `expires_in`.
3. Send `Authorization: Bearer <access_token>` when calling `POST /api/products`, `PUT /api/products/{id}`, or `DELETE /api/products/{id}`.
4. `GET /api/auth/me` returns the authenticated admin identity.

If required authentication environment variables are missing, login and protected operations fail closed with HTTP 503. Protected operations without a valid token return HTTP 401.

## Current scope and remaining work

This is a single-admin authentication foundation. The storefront admin UI still needs a login form and token handling. Add rate limiting, refresh/revocation strategy, and production database/migration management before public launch.
