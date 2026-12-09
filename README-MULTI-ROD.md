# Fisch Universe Macro — Windows-only experimental build

This is an experimental Windows desktop build. Android support and Android setup files have been removed from this branch.

## Install
1. Download this branch as a ZIP:
   https://github.com/Zeyzar/Fisch-Reel-References/archive/refs/heads/feature/fisch-universe-windows-phase1.zip
2. Extract it, open the `windows` folder.
3. Run `SETUP-DEPENDENCIES.bat` once.
4. Run `START-FISCH-AUTO.bat`.
5. Keep Roblox/Fisch visible on the desktop. F8 pauses/resumes; F9 stops.

## Vision monitor (new)
- Run `windows/START-VISION-MONITOR.bat` after dependencies are installed.
- 30 FPS target, medium preview (up to 960×540), transparent click-through window outline, and local debug screenshots.
- Capture is local only. The overlay currently outlines the selected window; it does not yet detect the fish or reelbar. See `windows/VISION-MONITOR-README.md`.

## Current capabilities
- Desktop screen capture using MSS/OpenCV.
- Basic reel-zone and fish-marker detection.
- Searchable rod list with unknown stats left unguessed.
- Basic cast + adaptive fish-marker steering.
- Experimental Pinion Aria note-color heuristic.
- Emergency release/stop controls.

## Important: not ready for unattended AFK
- **Oppressor auto-parry is NOT implemented yet.** The current Oppressor selection only uses basic fish tracking. It does not detect projectile landing/glow, align for parry, press Special Action, or handle the bounce.
- Pinion note tracking is experimental. A disappearing note is not reliable proof of a successful note hit, and the Resonance counter can be wrong.
- Auto-shake, Perfect Cast timing, auto-rejoin, saved-location navigation, and automatic boat handling are not implemented.
- Small reelbars and unusual display scaling still need live testing.

The next implementation stage should add a configurable Special Action key, visual projectile/glow state detection, first/second-parry state handling, and click-pulse versus hold steering. Those features must be validated in the user's live game before being called reliable.

## Input and safety
This program uses ordinary desktop screen capture and ordinary mouse/keyboard input only. It does not inject code into Roblox, read game memory, use executors, or bypass anti-cheat. Use the emergency stop if the game loses focus or detection becomes uncertain.

**This is a prototype, not a guaranteed AFK macro.**
