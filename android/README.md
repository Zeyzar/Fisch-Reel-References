# Fisch Macro Android (Samsung edition)

**Status: Android source starter — not a finished or tested APK.**

Target: Samsung Galaxy, Android 13 / One UI 5.1. Uses standard Android APIs: MediaProjection for user-approved screen capture, SYSTEM_ALERT_WINDOW for the floating control, and AccessibilityService as an input foundation.

The current build is a permission + floating-control foundation. It does NOT yet detect the Fisch reel UI or automate a complete catch. Do not treat Start as a working fishing macro yet.

## Build on Windows
1. Install Android Studio stable with Android SDK Platform 35 and Build Tools.
2. Open this android folder in Android Studio.
3. Let Gradle sync, then Build > Build Bundle(s) / APK(s) > Build APK(s).
4. Install the debug APK on the Samsung phone.
5. Open the app and grant overlay and screen-capture permissions.

Samsung notes: if overlay or capture stops while Roblox is open, check Settings > Apps > Fisch Macro > Appear on top and battery settings. Keep the app visible in Recent Apps while testing.

Next stage: calibrated reel-area detector, fish-marker tracking, and bounded touch actions. These require real screenshots and device testing; this source does not claim those features are finished.

No game memory access, code injection, exploit executor, or anti-cheat bypass is included.
