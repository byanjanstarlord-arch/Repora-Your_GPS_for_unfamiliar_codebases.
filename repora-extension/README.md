# Repora Chrome extension

The Manifest V3 extension uses Chrome's Side Panel API, vanilla JavaScript, and Chrome local storage. Start the Django backend at http://localhost:8000, then load this directory from chrome://extensions using **Load unpacked**. Open a public GitHub repository and click the Repora toolbar icon.

The panel detects repository, issue, and PR contexts. Analyze a repository, use Find Code or the file tree to open a file, and select Pin file to collect it in Investigation. Issue and PR views can export the findings as Markdown.

Run the [Node and Chrome tests](../docs/TESTING.md) from the workspace root. The development manifest uses GitHub and loopback host permissions. See the [deployment guide](../docs/ARCHITECTURE.md) for hosted API requirements.
