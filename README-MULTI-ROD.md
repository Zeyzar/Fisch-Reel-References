# Fisch Multi-Rod Adaptive (experimental)

This branch keeps the project separate from `main`. Download this branch as ZIP from GitHub.

## Windows
1. Extract the ZIP.
2. Open `windows/`.
3. Run `SETUP-DEPENDENCIES.bat` once.
4. Run `START-FISCH-AUTO.bat`.
5. Select **Polaris Serenade** or **Auto / Other Rod** and press Start.
6. F8 pauses/resumes; F9 stops.

The Windows version uses desktop screen capture and ordinary mouse input only. It does not inject code into Roblox, read game memory, use executors, or bypass anti-cheat.

### Rod profiles
- Polaris Serenade: starting profile values Control 0.40 and Resilience 40.
- Auto / Other Rod: uses live reel-zone geometry and conservative tracking defaults.
- Custom Calibration: currently a placeholder for future manual calibration.

Only the Polaris starting values are prefilled. Other rod stats have not been independently verified in this branch, so the app does not pretend to have exact presets for every rod. The live on-screen reel geometry is still used.

## Android
`android/` contains the implementation plan only, not a working APK. Android needs a separate MediaProjection + Accessibility implementation and device testing. Do not treat the Android folder as an installable app yet.

## Test status
Python syntax and repository contents are checked. It has **not** been tested live in Fisch. Detection may need adjustment for screen resolution, UI scale, display mode, and game updates. No guarantee of catches, streaks, or uninterrupted AFK operation.

Use in accordance with Roblox and Fisch rules.
