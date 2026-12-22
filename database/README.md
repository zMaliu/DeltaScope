# Database assets

Schema changes are managed by Alembic migrations under [backend/migrations](../backend/migrations).

- Apply migrations: `cd backend && python manage.py migrate`
- Create the first admin account from `ADMIN_ACCOUNT` / `ADMIN_PASSWORD`: `python manage.py bootstrap-admin`
- Apply migrations and bootstrap the admin in one step: `python manage.py setup`

Schema definitions live exclusively in the Alembic revision files; there is no standalone schema dump to maintain.
