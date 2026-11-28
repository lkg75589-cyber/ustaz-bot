# Work Log — Ustaz Bot

This file records development work performed on the repository. Each entry distinguishes code changes from validation and deployment status.

## 2026-11-28 — Make optional startup requests non-fatal

- **Reported issue:** The Mini App displayed a generic request failure and did not reliably finish opening.
- **Changes made:** In `index.html`, made chat-list and saved-history loading non-fatal so the core app can continue with a fresh local chat if those optional requests fail. In `bot (11).py`, made game-state and tile loading non-fatal during `/api/init`, while logging failures for diagnosis.
- **Files changed:** `index.html`, `bot (11).py`.
- **Deployment status:** PR #8 was merged into `main` as commit `fbe3115ef7b46cf1da27e5f8b6345c3b76ff178f`. Runtime verification was not available at merge time.
- **Validation status:** The GitHub Actions status was not confirmed for this change; the live server was not directly tested.

## 2026-11-28 — Restore the home dashboard as the app's default screen

- **Reported issue:** The Mini App opened directly into the empty "Ask the Teacher" chat screen. The chat screen is intended to open only when the user chooses the chat action.
- **Root cause found:** The frontend state initialized with `S.view: 'chat'`. Both the browser/back-navigation fallback and the Android back-button fallback also returned to `chat`, even though the app's home dashboard is implemented as `vHome()`.
- **Changes made:** Set the initial view to `home`; changed the navigation fallback in `back()` and `stepBack()` to return to `home`. Kept the explicit `newChat()` and "اسأل الأستاذ" action targeting `chat`, so chat remains an intentional, separate destination.
- **Files changed:** `index.html`.
- **Validation performed:** Verified all three expected source fragments existed before replacement. GitHub Actions CI run #57 completed successfully. No browser/device integration test or live-server test has been run yet.
- **Deployment status:** PR #9 was merged into `main` as commit `085456dc07492874f4f939f1ff7ddb41337d37ff`. The running bot has not yet been confirmed updated.
- **Next steps:** Trigger the bot's GitHub self-update with `/update`, then verify the home screen on a device.
