# Changelog — v1.0.1

- Preserved December 6 searchable rod selector, rod catalog, and original cast logic.
- Replaced reel steering with bounded velocity prediction, smoothing, hysteresis, and confidence gating.
- Rod Resilience now tunes prediction/switch timing conservatively.
- Controller state resets on intentional input release to avoid stale velocity on the next reel.
- Added focused unit tests for steering, confidence gating, geometry validation, loss release, and reset behavior.
- No claim of live-game stability; requires testing in the user's actual Fisch UI.
