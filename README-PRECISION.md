# Fisch Reel Precision — Windows Prototype

**Version:** 0.1.0  
**Build date:** 2026-12-15  
**Base source commit:** `3215ac27dea488e222499180b605e2557dc8c3f2`  
**Platform:** Windows desktop

This is a cautious prototype based on the existing Windows screen-capture project. It is **not yet a validated AFK macro** and is not certified to preserve a catch streak. Do not test it on a valuable streak.

## Main changes

- Removed the old heuristic that inferred rod Control/Resilience from the width of a colored track region.
- Kept the existing pixel-based fish cue detector, but made the steering prediction more conservative.
- When the reel area disappears for the configured interval, the app releases the mouse and enters `NEEDS_CONFIRMATION`.
- It will not increment its confirmed-catch count or cast again until the user visually checks the game and presses F6 / the confirmation button.
- Pinion note cues are still experimental. A cue disappearing no longer counts as a hit. Press F7 only after visually confirming a successful note; press F5 after a miss.
- Added sparse diagnostic screenshots under `windows/debug/`.
- Reduced the GUI button size and kept the window resizable.
- Added unit tests for the catch-confirmation gate.

## Important limitations — read before running

1. **White control-bar detection is not complete.** The current detector does not independently segment the white player-control rectangle. It still uses the existing colored track-region cue and its center as a provisional reference. The new controller deliberately does not pretend this is a measured rod Control or Resilience value.
2. **Cast meter is not visually calibrated.** Cast still uses the existing fixed 0.35-second hold. Perfect Cast targeting is not implemented.
3. **Auto Shake is not implemented.** Shake remains manual. The interface says so.
4. **No automatic special-action response is implemented.** Unknown or special visual events require manual attention.
5. **Pinion note recognition is experimental.** F7/F5 are manual confirmations; the app does not infer a successful note hit from a disappearing cue.
6. **Catch confirmation is a user confirmation, not OCR or game-state verification.** The displayed count means only that the user pressed F6 after checking the game. It is not the game's official streak counter.
7. **No live-game stability test was run for this build.** Do not assume this version will catch every fish or preserve a streak.

## Install

1. Extract the ZIP.
2. Open `windows/`.
3. Run `SETUP-DEPENDENCIES.bat`.
4. Run `START-FISCH-AUTO.bat`.
5. Keep Fisch visible on the desktop. The app uses ordinary screen capture and mouse/keyboard input.

For a screen-only diagnostic capture that sends **no input**, run `START-DIAGNOSTIC.bat`. It stores a screenshot every two seconds under `windows/debug/`; stop with Ctrl+C.

## Hotkeys

- **F5:** Report a Pinion note miss (resets the manually confirmed note chain).
- **F6:** Confirm that the catch result is visibly successful and allow the next cast.
- **F7:** Confirm a Pinion note hit after visually checking it.
- **F8:** Pause / resume.
- **F9:** Emergency stop; releases the held mouse button.

## Diagnostics

The macro log is `windows/fisch_precision_v1.log`. Sparse reel-area-missing frames are written to `windows/debug/`. Review the saved frames before changing HSV thresholds or controller timing.

## Mechanics references

The current wiki descriptions say Control changes the white control-bar size, Resilience changes fish-marker movement, and progress determines successful completion. This build does not yet measure the white bar independently, so those rod stats are intentionally not used as invented visual classifications.

- https://fisch.wiki/wiki/stats/
- https://fisch.wiki/wiki/resilience/
- https://fisch.wiki/wiki/fishing/
- https://fisch.wiki/wiki/pinions-aria/

## Testing status

The CI workflow runs Python syntax compilation and unit tests for the catch-confirmation gate. These checks do not replace image-based tests or an in-game test on the user's screen.
