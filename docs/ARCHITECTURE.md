# Architecture

Repora is a Manifest V3 extension with a vanilla JavaScript side panel. The service worker broadcasts tab activity. The panel checks the active tab and assigns requests to their repository and page context before rendering responses.

The Django REST service separates repository metadata, indexing, search, change analysis, and provider calls. The GitHub client handles external REST calls. The repository pipeline prepares an index outside the database transaction, then atomically publishes file, symbol, and relationship rows. PR collection and comparison run in a service and publish the PR, changed files, symbols, impact, and risk together.

SQLite is the local default. Set POSTGRES_DB and the POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_HOST, and POSTGRES_PORT settings to use PostgreSQL. Install requirements/production.txt for the PostgreSQL driver and WSGI server. Configure DEBUG=False, DJANGO_SECRET_KEY, ALLOWED_HOSTS, and explicit allowed origins. Apply migrations, run the WSGI app behind HTTPS, and use Django REST Framework token authentication for API clients. The unpacked extension is configured for the local backend. A hosted extension build needs an approved HTTPS host in its manifest and an authentication flow.

The analysis schema keeps repository snapshots keyed by repository, branch, commit SHA, and analysis version. Existing analysis IDs remain readable. New analyses record commit SHA, coverage and redacted text. Issue and PR records keep their analysis provenance. Investigation notes and pinned file metadata live in Chrome storage and require no account tables.
