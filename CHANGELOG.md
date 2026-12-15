# Changelog

## 0.1.0 — 2026-12-15

- Created a new immutable release branch from base commit `3215ac27dea488e222499180b605e2557dc8c3f2`.
- Replaced the automatic recast-after-disappearance behavior with a `NEEDS_CONFIRMATION` gate.
- Added F6 / GUI confirmation before another cast can begin.
- Added sparse debug-frame capture and a screen-only diagnostic utility.
- Removed the unsupported Control/Resilience auto-classification from the reel steering controller.
- Made steering prediction more conservative.
- Changed Pinion note counting to require manual F7 hit confirmation and F5 miss reset.
- Reduced GUI button height and font size; retained resizable window.
- Added unit tests for the catch-confirmation state gate.

### Not implemented / not validated

- Independent white control-rectangle segmentation.
- Visual cast-meter / Perfect Cast timing.
- Automated Shake.
- Automatic response to unrecognized special visual events.
- Image-based replay tests and live-game validation.
