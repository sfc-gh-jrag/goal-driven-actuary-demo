"""Turn a CDP screencast frame folder (<epoch>.jpg) into a constant-rate mp4 that keeps real timing.
  python3 screencast_to_mp4.py <frames_dir> <out.mp4> [fps]"""
import os, subprocess, sys
d, out = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2]); fps = float(sys.argv[3]) if len(sys.argv) > 3 else 10
fr = sorted((float(f[:-4]), f) for f in os.listdir(d) if f.endswith(".jpg"))
lst = os.path.join(d, "concat.txt")
with open(lst, "w") as f:
    for (t, n), nxt in zip(fr, fr[1:] + [(fr[-1][0] + 1, None)]):
        f.write(f"file '{n}'\nduration {max(0.001, nxt[0] - t):.3f}\n")
    f.write(f"file '{fr[-1][1]}'\n")
subprocess.run(["nice", "-n", "15", "ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst,
                "-vf", f"fps={fps},scale=trunc(iw/2)*2:trunc(ih/2)*2", "-c:v", "h264_videotoolbox", "-b:v", "6M", "-pix_fmt", "yuv420p", out], check=True)
print(out, len(fr), "frames", f"{fr[-1][0] - fr[0][0]:.0f}s")
