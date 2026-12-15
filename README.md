# Fisch Reel Precision — Windows

Version 1.0.0 • Build 2026-12-15

## Scope
Windows-only, screen-capture-based reel assistant. It uses ordinary desktop capture and mouse input; it does not inject code into Roblox, inspect game memory, or bypass anti-cheat.

## Setup
1. Extract the ZIP.
2. Open `windows/`.
3. Run `SETUP-DEPENDENCIES.bat`.
4. Run `START-FISCH-AUTO.bat`.
5. Equip a rod and cast manually in Fisch.
6. Start Reel Monitor. It searches for the reel rail, white player-control slider, and fish pointer.

## Controls
- Start Reel Monitor: starts visual monitoring.
- F8: pause/resume.
- F9: emergency stop and release mouse input.
- F10: confirm a catch only after you have verified that the fish appeared in your inventory.
- Diagnostic Only: capture and detect without sending mouse input.

## Catch / streak protection
When the reel UI disappears, the app does not assume success and does not auto-cast. It enters NEEDS_CONFIRMATION. Inspect the game; press CONFIRM CATCH / NEXT only after a confirmed catch. If the catch failed or is uncertain, stop the macro and handle the next cast manually.

## Passive / skills
Pinion note detection is experimental and reports only visible note candidates. A disappearing note is not considered a successful hit. Unknown visual events require manual intervention. No automated weapon/attack response is included.

## Not implemented in 1.0.0
- Automated cast-meter detection and perfect-release timing.
- Automated Shake detection/clicking.
- Verified catch toast/inventory recognition.
- Rod-specific passive skill automation.
- Live calibration against every Fisch UI scale, lighting condition, rod and display configuration.

## Diagnostics
When the marker or reel HUD cannot be detected, a cropped screenshot is written to `windows/debug/` at most every two seconds. Screenshots remain local.

## Testing
Run:
```powershell
python -m unittest discover -s tests -v
python -m compileall -q windows tests
```

Experimental build only. Live Fisch testing has not been performed by CI. Do not treat this as a proven unattended AFK macro.
