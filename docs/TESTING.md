# Testing

From repora-backend:

~~~powershell
python manage.py test tests
python manage.py check
python manage.py makemigrations --check --dry-run
~~~

From the repository root:

~~~powershell
node repora-extension/tests/extension-tests.js
node repora-extension/tests/browser-smoke.mjs
~~~

The backend suite covers service fixtures and Django REST workflows with mocked GitHub and AI responses. The Chrome smoke test starts an isolated profile, loads the real unpacked MV3 extension using Chrome's local DevTools pipe, and drives the side-panel document with fixture API responses. It requires Node 22 and a Chrome or Chromium executable supporting the unpacked extension DevTools command. Pass the browser executable as the first argument if Chrome is installed outside the default Windows location.

For live verification, run the backend, load the extension in Chrome, and open a public repository that uses a default branch other than main. Analyze it, inspect a search result and its GitHub line link, then open an issue and a PR in the same repository. Inspect the reported revisions and coverage, run Ask Repora, and export a report. Browser fixtures do not validate live GitHub, external model availability, or a PostgreSQL deployment.
