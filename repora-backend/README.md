# Repora backend

Django REST Framework serves repository snapshots, search, issue and PR analysis, and evidence-based answers. See the [root setup instructions](../README.md) and [deployment guide](../docs/ARCHITECTURE.md).

Run python manage.py migrate after updating. The default local database is SQLite. The production requirements add PostgreSQL support and a WSGI server. API tokens and external service credentials belong in the backend environment.

Run python manage.py test tests or python tests/run_all_tests.py from this directory. See the [testing guide](../docs/TESTING.md) for browser and manual checks.
