# Changelog

## 1.0.0 — 2026-12-15
- Replaced the previous green-area heuristic with separate dark reel-rail, white control-slider, vertical marker, and progress-bar detection.
- Steering now uses the measured white slider center/width and bounded marker-velocity prediction; it no longer invents Control/Resilience classes from screen width.
- Reel UI disappearance no longer increments a catch counter or triggers an automatic recast. It enters NEEDS_CONFIRMATION and requires the user to verify that the catch appeared in inventory.
- Added F10/manual catch confirmation, smaller controls, diagnostic-only mode, and periodic debug screenshots on detection loss.
- Pinion note disappearance is no longer counted as a successful note hit or Resonance.
- Automatic cast timing and automatic Shake are intentionally disabled in this build. Cast manually; only the reeling monitor provides input. This avoids reusing the old fixed-duration cast and uncalibrated Shake clicks.
- No automated weapon/attack response is included.

## Verification
- Synthetic OpenCV detector tests are included under tests/.
- Live Fisch testing was not performed by the build process. Do not treat this experimental build as proven AFK-safe.
