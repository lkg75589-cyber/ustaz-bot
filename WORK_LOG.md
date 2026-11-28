# Work Log — Ustaz Bot

This file records development work performed on the repository. Each entry distinguishes code changes from validation and deployment status.

## 2026-11-28 — Restore the home dashboard as the app's default screen

- **Reported issue:** The Mini App opened directly into the empty "Ask the Teacher" chat screen. The chat screen is intended to open only when the user chooses the chat action.
- **Root cause found:** The frontend state initialized with `S.view: 'chat'`. Both the browser/back-navigation fallback and the Android back-button fallback also returned to `chat`, even though the app's home dashboard is implemented as `vHome()`.
- **Changes made:** Set the initial view to `home`; changed the navigation fallback in `back()` and `stepBack()` to return to `home`. Kept the explicit `newChat()` and "اسأل الأستاذ" action targeting `chat`, so chat remains an intentional, separate destination.
- **Files changed:** `index.html`.
- **Validation performed:** Verified all three expected source fragments existed before replacement and confirmed the updated file was committed to the working branch. No browser/device integration test or live-server test has been run yet.
- **Deployment status:** Committed to branch `fix/restore-home-as-default`; not yet merged or deployed.
- **Next steps:** Review the diff, run the repository CI checks, merge if checks pass, then trigger the bot's GitHub self-update and verify the home screen on a device.
