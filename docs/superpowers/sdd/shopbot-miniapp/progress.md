# SDD ledger — plan: docs/superpowers/plans/2026-12-08-shopbot-miniapp.md

- Workspace: GitHub branch `shopbot-miniapp` in `w1zxt/telegram-order-bot`; this environment has no local git worktree/sdd scripts, so the isolated branch is the workspace.
- Base: `main` at branch creation.
- Spec: `docs/superpowers/specs/2026-12-08-six-telegram-projects-design.md` in `w1zxt/w1zxt.github.io`.
- Pre-flight shared interfaces:
  - Task 1 → Task 3: `verify_init_data` returns verified Telegram user identity; API dependency consumes it.
  - Task 2 → Task 3: catalog/cart/order query methods supply API responses and ownership-scoped data.
  - Task 3 → Task 4/5: API route and auth-header contracts consumed by bot and frontend.
  - Task 4 → Task 6: optional `WEBAPP_URL` and API entry point must be documented and exercised in CI.
  - Task 5 → Task 6: npm lockfile, test and build commands consumed by CI.
- Ruling: Use a GitHub feature branch instead of a local worktree — the available connected GitHub tools can create and inspect branch commits, but no local repository/worktree tool is available; cost if wrong is slower test iteration, mitigated by GitHub Actions.
- Ruling: Keep the current aiogram storefront operational when `WEBAPP_URL` is absent — preserves backwards compatibility with the current public project and existing bot users.
- Ruling: Do not add a separate web admin panel or payment provider — outside the approved first-version scope.

Task 1: complete (commit 27f1d75..b752ed1, tests: pytest on Python 3.11/3.12/3.13 → all 3 matrix jobs passed; RED run 27f1d75 showed 9 expected failures because auth module was absent, then GREEN run b752ed1 passed).

Task 2: complete (commit bff0318..355ed4c, tests: pytest on Python 3.11/3.12/3.13 → all 3 matrix jobs passed; RED run bff0318 showed the three expected missing migration/filter/history behaviors).

Task 3: complete (commit 7ca35f1..feade97, tests: pytest on Python 3.11/3.12/3.13 → all 3 matrix jobs passed. RED run 7ca35f1 showed 9 missing-API failures; diagnostic run 6e53ee9 exposed dependency injection being interpreted as a required query parameter; changed endpoint dependency declarations to the supported default-Depends form, then GREEN run 0b2bbfe and final full-suite run feade97 passed on all 3 versions).
Ruling: Use default-parameter FastAPI dependency declarations instead of Annotated metadata — CI evidence showed FastAPI 0.165 treated the postponed Annotated dependency as a query parameter; default Depends fixed the root cause and preserved the approved API contract.

Task 4: complete (commit ad27f9c..0b0c310, tests: pytest on Python 3.11/3.12/3.13 → all 3 matrix jobs passed; RED run eebb0a0 showed the missing optional setting and Mini App keyboard button. Added WEBAPP_URL, WebAppInfo launch button, legacy fallback, API console script, and environment example).

Task 5: complete (commit 651c561..adfded3, frontend verification: Vitest 3 test files / 6 tests passed; TypeScript check and Vite production build passed; npm audit reported 0 vulnerabilities after upgrading Vitest to 5.1.2; Python matrix remained green on 3.11/3.12/3.13).
Ruling: Upgrade Vitest to 5.1.2 — npm audit identified two critical and one moderate advisory in Vitest 3.2.7/tinypool; 5.1.2 was the registry-reported non-vulnerable fix, confirmed by a clean audit.
Ruling: Do not load remote Google Fonts — use system font stacks to avoid an unnecessary third-party network dependency in the Mini App.


Task 6: complete (final pre-squash verification at commit 1d054cd, GitHub Actions: Python 3.11/3.12/3.13 all green; 63 pytest tests passed; frontend CI used the committed npm lockfile, npm audit found 0 vulnerabilities, 9 Vitest tests passed, TypeScript/Vite production build passed).
Ruling: CI must be read-only and use the committed lockfile — removed the workflow's automatic lockfile generation/push, reduced token permissions to contents: read, and pinned checkout/setup-python/setup-node to verified Node 24 action commit SHAs.
Ruling: Require HTTPS for WEBAPP_URL and external product images; allow plain HTTP only for loopback API development. Reject API base URLs containing credentials, query strings or fragments.
Ruling: Validate checkout phone numbers server-side (7–15 digits) and require positive Telegram admin IDs. Empty DATABASE_PATH falls back to the documented SQLite file.
Ruling: Serialize checkout with BEGIN IMMEDIATE — a concurrency regression test first reproduced two orders from the same cart, then passed after the transaction fix.
Ruling: Return a typed order snapshot from POST /api/orders, including created_at and normalized item snapshots; the frontend now confirms the saved response directly instead of depending on a second network refresh.
Ruling: Use a fixed synthetic HMAC test vector rather than embedding a live-looking Telegram bot token in the test source.
Ruling: Keep the six seeded demo products identical to the Russian local-preview catalog; seeding runs only when the database is empty, so existing stores are not overwritten.
Ruling: Use one shared phone-number validator in the Mini App API and legacy bot checkout (7–15 digits, international punctuation); customer-facing bot, admin and API messages use Russian to match the storefront.
