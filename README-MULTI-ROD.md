# Fisch Multi-Rod Adaptive (experimental)

This branch keeps the macro separate from `main`. To download it, open this branch and use **Code → Download ZIP**.

## Windows
1. Extract the ZIP.
2. Open `windows/`.
3. Run `SETUP-DEPENDENCIES.bat` once.
4. Run `START-FISCH-AUTO.bat`.
5. Type part of your rod's name in **CARI ROD**, then choose it from **PILIH ROD**.
6. F8 pauses/resumes; F9 stops.

The Windows version uses desktop screen capture and ordinary mouse input only. It does not inject code into Roblox, read game memory, use executors, or bypass anti-cheat.

## Rod catalog and small-bar detection
- The searchable catalog currently contains 141 distinct rod names transcribed from the Fisch Wiki page/search results. The wiki reports 213 rods total, so this catalog is **not yet exhaustive**; rods not listed can use **Auto / Other Rod**.
- Control and Resilience are filled only where the wiki result clearly exposes both values. Unknown values are deliberately left on the automatic screen-detection fallback rather than guessed.
- The detector now accepts much narrower reel zones (down from a 16% screen-width minimum to an adaptive 3.5% threshold, with a 24 px floor). The controller also uses the detected bar's actual width for its deadband and a shorter prediction/switch interval, intended to make narrow bars less sluggish.
- Rod stats help tune prediction and smoothing; they do not change the game's bar. Passives, baits, enchantments, mutations, UI scale and game updates may change what appears on screen.

Sources:
- [Fisch Wiki — Fishing Rods](https://fisch.wiki/wiki/fishing-rods/)
- [Fisch Wiki — Stats](https://fisch.wiki/wiki/stats/)

## Android
`android/` contains the implementation plan only, not a working APK. Android needs a separate MediaProjection + Accessibility implementation and device testing. Do not treat the Android folder as an installable app yet.

## Test status
The GitHub branch contents were updated, but a full runtime test and live Fisch test have **not** been completed. The narrow-bar changes are a targeted fix, not a guarantee of perfect tracking, catches, streaks, or uninterrupted AFK operation.

Use in accordance with Roblox and Fisch rules.
