from __future__ import annotations

import argparse
import time
from datetime import datetime
from pathlib import Path

import cv2
import mss


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Capture Fisch's lower-screen area for visual diagnostics. No input is sent."
    )
    parser.add_argument("--interval", type=float, default=2.0,
                        help="Seconds between screenshots (default: 2.0)")
    parser.add_argument("--output", type=Path, default=Path(__file__).resolve().parent / "debug",
                        help="Output folder")
    args = parser.parse_args()

    if args.interval < 0.5:
        parser.error("--interval must be at least 0.5 seconds")

    args.output.mkdir(parents=True, exist_ok=True)
    print("Diagnostic-only capture started. No mouse or keyboard input will be sent.")
    print("Press Ctrl+C to stop. Keep Roblox/Fisch visible.")
    try:
        with mss.mss() as sct:
            if len(sct.monitors) <= 1:
                raise RuntimeError("Desktop monitor was not found.")
            monitor = sct.monitors[1]
            top = int(monitor["height"] * 0.60)
            bottom = int(monitor["height"] * 0.94)
            region = {
                "left": monitor["left"],
                "top": monitor["top"] + top,
                "width": int(monitor["width"]),
                "height": max(80, bottom - top),
            }
            while True:
                frame = sct.grab(region)
                image = cv2.cvtColor(
                    cv2.cvtColor(
                        __import__("numpy").array(frame),
                        cv2.COLOR_BGRA2BGR,
                    ),
                    cv2.COLOR_BGR2RGB,
                )
                stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
                path = args.output / f"diagnostic-{stamp}.png"
                if not cv2.imwrite(str(path), image):
                    raise RuntimeError(f"Could not write screenshot: {path}")
                print(path)
                time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nDiagnostic capture stopped.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
