package cc.zeyzar.fischmacro

import android.accessibilityservice.AccessibilityService
import android.view.accessibility.AccessibilityEvent

class MacroAccessibilityService : AccessibilityService() {
    override fun onAccessibilityEvent(event: AccessibilityEvent?) { /* no automated gestures in this starter build */ }
    override fun onInterrupt() = Unit
}
