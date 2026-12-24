# Save the frontmost on-screen Chrome window as a PNG: python3 grab.py <name>
import sys, subprocess, Quartz
ws = Quartz.CGWindowListCopyWindowInfo(Quartz.kCGWindowListOptionOnScreenOnly | Quartz.kCGWindowListExcludeDesktopElements, 0)
c = [w for w in ws if w.get("kCGWindowOwnerName") == (sys.argv[2] if len(sys.argv) > 2 else "Google Chrome") and w.get("kCGWindowLayer") == 0 and w["kCGWindowBounds"]["Width"] > 800]
w = c[0]  # list is front-to-back
out = f"/Users/jrag/Projects/goal-driven-actuary-demo/demo_recording/walkthrough_v4/stills/{sys.argv[1]}.png"
subprocess.run(["screencapture", "-x", "-o", "-l", str(w["kCGWindowNumber"]), out], check=True)
print(out, w.get("kCGWindowName"), w["kCGWindowBounds"])
