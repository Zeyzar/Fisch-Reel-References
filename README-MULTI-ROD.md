# Fisch Multi-Rod Adaptive — Reel Stability Merge v1.0.1

This release keeps the December 6 searchable rod selector and cast/reel state flow as its base, then replaces only the reel steering core with a bounded predictive controller.

## What is preserved
- Searchable rod name field and rod dropdown.
- Existing rod catalog and profile display.
- Original cast hold/timing and cast state machine.
- F8 pause/resume and F9 stop.
- Ordinary screen capture and mouse input only.

## Reel steering change
- Uses the detected fish marker and the live detected green-zone left/right edges from the original detector.
- Applies bounded velocity prediction, exponential smoothing, a bar-relative deadband, and switch hysteresis.
- Resilience profile tunes prediction and switch timing conservatively.
- Resets controller memory on release so stale velocity does not carry into a new cast or after a lost marker.

## Windows setup
1. Extract the ZIP.
2. Open `windows/`.
3. Run `SETUP-DEPENDENCIES.bat` once.
4. Run `START-FISCH-AUTO.bat`.
5. Search your rod name in `CARI ROD`, then select it in `PILIH ROD`.
6. Keep Roblox visible and focused. F8 pauses/resumes; F9 stops.

## Test status and limitations
- Controller unit tests and Python syntax checks are included.
- The old screen detector and cast routine are preserved because the user reports that this version's cast works.
- No live Fisch session was available for validation of the merged steering behavior. It is a targeted stability experiment, not a guarantee of uninterrupted catches or streak preservation.
- Rod-stat entries remain the historical catalog's data and may need verification against current in-game stats.
- This build does not implement passive/skill automation.

Use in accordance with the game and platform rules.
