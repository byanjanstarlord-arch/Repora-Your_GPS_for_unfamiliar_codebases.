# Security and privacy

Repora handles public GitHub repositories. It checks GitHub visibility before ingestion and change analysis, rejects private and internal repositories, and hides analyses marked private. Refresh and status checks revalidate visibility. A snapshot that was previously public remains stored until removed by an operator.

Source ingestion skips credential paths, private key and certificate files, and symlinks. The backend redacts known credential formats before indexing excerpts, storing patch previews, or building provider requests. Redaction is pattern based and cannot recognize every possible embedded secret. Repository content, comments, and provider output are untrusted text. The panel escapes dynamic evidence and restricts links generated from it to GitHub HTTPS.

Local DEBUG mode permits anonymous development requests. Bind the server to loopback. With DEBUG=False, use an environment-provided secret key, configure allowed hosts and CORS origins, authenticate API clients with a DRF token or session, and terminate HTTPS at the deployment edge. Request limits and throttling are configured in Django. The default throttle cache is process local, so hosted deployments should also enforce rate limits at their edge.

Keep GitHub and AI credentials on the backend. Provider errors omit raw response bodies, prompts, and credentials. The Chrome workspace stores pins, revision links, and personal notes locally. Markdown exports are generated in the panel.
