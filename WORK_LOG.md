# Work Log — Ustaz Bot

## 2026-11-28 — Restore bottom navigation and constrain the mobile viewport

- **Reported issue:** The bottom tabs were missing, and the home page scrolled as one oversized document instead of keeping the app shell stable within the phone viewport.
- **Root causes found:** `render()` unconditionally set the bottom navigation element `#tabs` to hidden, despite the existing five-tab `TABS` configuration. The screen content had no dedicated bounded scrolling region.
- **Changes made:** Render the five existing navigation tabs and mark the current tab active; hide them only on immersive views (chat, quiz, video watch, and world). Wrap page content in a flex child with independent vertical scrolling. Constrain the app shell to the dynamic viewport, keep the header fixed, and size the chat view to its available region.
- **Files changed:** `index.html`.
- **Validation performed:** Source inspection confirmed the unconditional tab hiding and absence of a bounded content region. The CI workflow is configured to run on pull requests and pushes to `main`; its result for this merge is being checked. Physical Android/Telegram testing remains pending.
- **Deployment status:** PR #10 merged into `main` as commit `a625efcdbf53b99463c984a5d68d8f0a435cddaf`. The running bot has not yet been confirmed updated.
- **Next steps:** Verify CI, trigger the bot's GitHub self-update, and test the navigation and viewport on the user's Android device.
 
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
