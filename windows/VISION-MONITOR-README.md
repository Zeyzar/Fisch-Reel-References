# Fisch Vision Monitor — Windows

## Start
1. Run SETUP-DEPENDENCIES.bat in this folder.
2. Run START-VISION-MONITOR.bat.
3. Select the visible Roblox/Fisch window.
4. Click Use selected window, then Start monitoring.

## Defaults
- Capture target: 30 FPS (actual FPS depends on PC load).
- Preview quality: medium, max 960×540, aspect ratio preserved.
- Transparent topmost overlay: enabled and click-through.
- Debug screenshot option: enabled. Capture errors save a throttled screenshot when a recent frame exists; manual save is also available.
- All capture and image processing stays on this PC.

## Limits
The overlay outlines the selected window only. It does not yet identify the fish, reelbar, or note targets. Those visual detectors must be separately integrated and validated. Window decorations and DPI scaling can affect the outline alignment. Windowed or borderless mode is recommended for initial testing. This is a monitoring utility, not a verified fishing controller.
