# Fisch Multi-Rod Adaptive (experimental)

This branch keeps the macro separate from `main`. To download it, open this branch and use **Code → Download ZIP**.

## Windows
1. Extract the ZIP.
2. Open `windows/`.
3. Run `SETUP-DEPENDENCIES.bat` once.
4. Run `START-FISCH-AUTO.bat`.
5. Select the rod you are using and press Start.
6. F8 pauses/resumes; F9 stops.

The Windows version uses desktop screen capture and ordinary mouse input only. It does not inject code into Roblox, read game memory, use executors, or bypass anti-cheat.

## Rod profiles
The dropdown includes these profiles, using Control and Resilience values listed on the Fisch Wiki's Crystal Cove rod table:
- Polaris Serenade — Control 0.40, Resilience 40%.
- Chrysalis — Control 0, Resilience 100%.
- Wingripper — Control 0.22, Resilience 22%.
- Noctone — Control 0.25, Resilience 65%.
- Axe of Rhoads — Control 0.25, Resilience 65%.
- Cinderstring — Control 0, Resilience 70%.
- Eardrum Rod — Control 0.30, Resilience 15%.
- Test Rod — Control 0.15, Resilience 15%.
- Auto / Other Rod and Custom Calibration — fallback profiles when using a rod not listed above.

The profile values tune the controller's prediction, smoothing and switching thresholds. They do not change the game's reel bar. The detector still reads the visible reel zone and fish marker. Rod passives, baits, enchantments, mutations and game updates can affect actual behavior, so these are starting profiles, not guarantees.

## Android
`android/` contains the implementation plan only, not a working APK. Android needs a separate MediaProjection + Accessibility implementation and device testing. Do not treat the Android folder as an installable app yet.

## Test status
The GitHub branch contents were verified after upload. A full runtime test and live Fisch test have **not** been completed. Detection may need adjustment for screen resolution, UI scale, display mode, and game updates. No guarantee of catches, streaks, or uninterrupted AFK operation.

Use in accordance with Roblox and Fisch rules.
