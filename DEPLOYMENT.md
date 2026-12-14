# Deployment Guide

This guide does not deploy or publish the project automatically.

## Backend on Render

1. Create a PostgreSQL database and copy its provided connection URL.
2. Create a new Render Web Service from this repository.
3. Use:
   - Build command: `pip install -r requirements.txt`
   - Start command: `python -m uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT`
   - Health check: `/api/health`
4. Configure:
   - `DATABASE_URL`
   - `SECRET_KEY`
   - `CORS_ORIGINS`
   - `GEMINI_API_KEY`
   - `ENVIRONMENT=production`
   - `JWT_ALGORITHM=HS256`
   - `ACCESS_TOKEN_EXPIRE_MINUTES=30`
   - `MAX_UPLOAD_SIZE=10485760`
5. `DATABASE_URL` can be a PostgreSQL URL or a Render PostgreSQL URL. The app normalizes PostgreSQL URLs for SQLAlchemy and psycopg.
6. Render disk storage is required for persistent uploaded food images. The default upload directory is ephemeral on many hosted platforms.

## Database migration

`initialize_database()` calls SQLAlchemy `create_all` and preserves existing
rows. It includes lightweight SQLite/PostgreSQL column migration logic for
existing installations.

For PostgreSQL migrations, deploy the application first with a new or migrated
database, verify startup logs and `/api/health`, then create the initial admin:

```text
python -m backend.app.create_admin
```

Run this in an authorized backend shell or deployment command environment.

Do not use SQLite in production as the only persistent database. Local SQLite
is preserved by default and must not be uploaded or overwritten.

## Static frontend

The frontend can be deployed on Vercel or another static host. Set the backend
URL once in `frontend/js/runtime-config.js`:

```javascript
window.FOODRESCUE_API_BASE_URL = "https://replace-with-your-backend.example";
```

Do not commit a real backend URL or secret in that file. For Vercel, publish
the `frontend` directory as the project root. Existing relative HTML, CSS,
JavaScript, and dashboard paths are preserved.

## Secret rotation

Generate a new JWT secret for production. Generate a new Gemini key if any
credential was exposed. Never place Gemini or JWT secrets in frontend files.
