# Fisch Universe Macro — Windows Phase 1 (experimental)

This branch is the Windows-first continuation of the supplied multi-rod macro. It is intentionally separate from `main`.

## Download
Open this branch and choose **Code → Download ZIP**:
https://github.com/Zeyzar/Fisch-Reel-References/tree/feature/fisch-universe-windows-phase1

## Windows setup
1. Extract the ZIP.
2. Open `windows/`.
3. Run `SETUP-DEPENDENCIES.bat` once.
4. Run `START-FISCH-AUTO.bat`.
5. Search/select your rod. Black Fairy is the initial selected profile; Oppressor, Noiseform, and Pinion Rod are present as unknown-stat profiles.
6. Select **Pinion Aria (Experimental)** for heuristic music-note target priority.
7. **Oppressor (Basic Reel Only)** still uses standard fish tracking; its special passive is not automated.
6. Keep Fisch visible on the desktop. F8 pauses/resumes; F9 stops.

The macro uses desktop screen capture and ordinary mouse input. It does not inject code into Roblox, read game memory, use executors, or bypass anti-cheat.

## Phase 1 changes
- Lowered the minimum detected reel-zone width from a 24 px / 3.5% floor to an adaptive 10 px / 1.2% floor, so narrow zones have a chance to be detected.
- Relaxed row/band thresholds to avoid rejecting smaller UI elements too early.
- Added a minimum confidence gate: when the marker read is uncertain, the macro releases the mouse instead of steering from a questionable detection.
- Added Black Fairy, Oppressor, Noiseform, and Pinion Rod to the searchable rod list. Their stats remain unknown until verified; they use live screen geometry rather than guessed rod stats.
- Added experimental Pinion note-first / fish-second tracking and a tentative seven-note Resonance counter.
- Default selected profile is Black Fairy.

## Not implemented yet
These requested systems are **not part of this phase** and must not be treated as working:
- verified automatic passive/parry for Oppressor; Pinion note tracking is experimental and may misread visual effects;
- universal auto-shake;
- visual Perfect Cast timing and a selectable Perfect/Normal cast mode;
- auto-rejoin;
- saved land location validation and automatic character navigation;
- automatic boat purchase;
- Android APK.

Passive mechanics need per-rod visual references and controlled tests. The macro must not blindly press action keys when a prompt is ambiguous. Rejoin/navigation also require separate state detection and testing.

## Known limitations and test status
The reel detector still uses color/shape heuristics. It can miss unusual UI themes, display scaling, overlays, or future Fisch UI changes. The new narrow-zone thresholds are a targeted improvement, not a guarantee of perfect tracking or uninterrupted AFK. A live Fisch test on the user's laptop is still required. No claim is made that every rod or passive works.

Use in accordance with Roblox and Fisch rules.
