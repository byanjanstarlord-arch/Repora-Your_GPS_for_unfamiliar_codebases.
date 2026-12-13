# Contributing to Repora

Thank you for contributing to Repora! Please follow these guidelines to keep the codebase clean, performant, and reliable.

---

## 1. Development Principles

1. **Evidence-Grounded Intelligence:** Never invent data, claim tests passed when they weren't run, or output fake percentage precision.
2. **Vanilla Frontend Discipline:** The Chrome extension must remain pure vanilla HTML5, CSS, and ES6 JavaScript. Do not introduce React, Vue, Svelte, JSX, TSX, or bundlers.
3. **Defense in Depth:** Always wrap untrusted user input using `wrap_untrusted_content()` and pass code snippets through the credential redactor before providing them to AI prompts.
4. **Complete Implementation:** No placeholder functions or stubbed UI components disguised as finished features.

---

## 2. Local Setup & Verification

### Backend Tests
Ensure all Django unit and integration tests pass before submitting changes:
```bash
# Activate virtual environment
repora-backend\.venv\Scripts\activate

# Run full backend test suite
python repora-backend/manage.py test tests.test_all_services tests.test_v02_change_intelligence
```

### Extension Tests
Run the Node-compatible extension unit tests:
```bash
node repora-extension/tests/extension-tests.js
```

### Loading Extension in Chrome
1. Navigate to `chrome://extensions`.
2. Enable Developer Mode.
3. Click "Load unpacked" and select `repora-extension/`.
4. Test navigation on GitHub repository root, issues (`/issues/123`), and PRs (`/pull/123`).
