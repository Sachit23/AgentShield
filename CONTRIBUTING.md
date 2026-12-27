# Contributing

Branch from main and keep each pull request focused on one change. Run the checks below from the repository root. Add regression tests when changing a routing decision and include screenshots for UI changes.

Use synthetic requests in reports. Keep credentials, user prompts, generated datasets, checkpoints and adapter archives out of Git. Always distinguish rule-based demo results from real GPU measurements. Never treat a model label as authorization.

## Development checks

```sh
python -m pip install -r requirements-dev.txt
python -m unittest discover -v
node --test tests/ui.test.mjs
python -m playwright install chromium
python -m tests.browser
```

Use Node 24 for the frontend unit tests. GitHub Actions checks pull requests and pushes to main, captures desktop and phone screenshots and builds the CPU image. GPU inference requires separate verification.
