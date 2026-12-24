# v4: real cast_r1 console screencast + real GitHub captures (presenter console, Clarity UM, Slack, Jira, GitHub, Drive), app fills ~95% of the frame on the dark stage,
# eased camera moves that zoom onto the section the narration is talking about.
import json, subprocess, os
V2 = "/Users/jrag/Projects/goal-driven-actuary-demo/demo_recording/walkthrough_v4"
W = "/Users/jrag/Projects/goal-driven-actuary-demo/demo_recording/walkthrough_v4"
ST = f"{W}/stills"
N = json.load(open(f"{V2}/narration.json"))
FW, FH, PX, PY = 1824, 1026, 48, 27          # app surface on the 1920x1080 stage
def dur(p): return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p], capture_output=True, text=True).stdout)
def run(a): r = subprocess.run(["nice", "-n", "15"] + a, capture_output=True, text=True); assert r.returncode == 0, r.stderr[-900:]

# A shot: (kind, source, share of chapter, start view, end view[, (video in, out)]).
# A view is (cx, cy, w) in 0-1 of the console frame (1440x900): centre and visible width (height follows 16:9).
# Video clips come from console_cast_r1.mp4, a real-time screencast of run cast_r1: video t = test t - 9 s (night_cast_r1.log).
TOP, GRAPH, RIGHT, FEED, MLR = (0.5, 0.2, 0.75), (0.33, 0.55, 0.66), (0.81, 0.55, 0.42), (0.81, 0.66, 0.42), (0.81, 0.42, 0.40)
SHOTS = {
 "v01": [("video", "console", 1.0, (0.5, 0.5, 1.0), (0.5, 0.42, 0.78), (1, 14))],
 "v02": [("video", "console", .55, (0.5, 0.5, 1.0), GRAPH, (133, 190)),
         ("video", "console", .45, GRAPH, RIGHT, (190, 213))],
 "v03": [("video", "console", 1.0, (0.5, 0.5, 1.0), RIGHT, (205, 222))],
 "v04": [("video", "console", 1.0, TOP, (0.3, 0.1, 0.5), (213, 226))],
 "v05": [("video", "console", 1.0, (0.5, 0.58, 0.84), (0.5, 0.52, 0.78), (226, 300))],   # below the status bar (a transient connection banner)
 "v06": [("video", "console", 1.0, (0.5, 0.58, 0.84), GRAPH, (300, 403))],
 "v07": [("video", "console", .5, (0.5, 0.5, 1.0), (0.5, 0.42, 0.8), (403, 418)),
         ("video", "console", .5, (0.5, 0.42, 0.8), MLR, (418, 440))],
 "v08": [("video", "console", 1.0, (0.5, 0.5, 1.0), FEED, (440, 561))],
 "v09": [("video", "console", .5, TOP, (0.3, 0.1, 0.5), (561, 579)),
         ("video", "console", .5, (0.5, 0.5, 1.0), MLR, (579, 615))],
 "v10": [("still", "gh_1.png", .4, (0.5, 0.5, 1.0), (0.38, 0.30, 0.55)),
         ("still", "gh_2.png", .3, (0.5, 0.5, 1.0), (0.45, 0.40, 0.70)),
         ("video", "console", .3, (0.5, 0.5, 1.0), GRAPH, (615, 710))],
 "v11": [("video", "console", .35, (0.5, 0.5, 1.0), MLR, (754, 790)),
         ("video", "console", .65, (0.5, 0.5, 1.0), GRAPH, (790, 1000))],
 "v12": [("video", "console", .5, (0.5, 0.5, 1.0), FEED, (1000, 1013)),
         ("video", "console", .5, FEED, TOP, (1013, 1063))],
 "v13": [("video", "console", 1.0, TOP, GRAPH, (1063, 1135))],
 "v14": [("video", "console", .55, (0.5, 0.5, 1.0), MLR, (1135, 1241)),
         ("video", "console", .45, MLR, FEED, (1241, 1245.5))],
}
CARDS = {"v00", "v15", "v16"}
os.makedirs(f"{W}/seg", exist_ok=True)

def padded(still):
    """Pad a still onto a 16:9 dark canvas (keeps full resolution) -> path, width, height."""
    out = f"{W}/seg/pad_{still}"
    iw, ih = [int(x) for x in subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height", "-of", "csv=p=0", f"{ST}/{still}"], capture_output=True, text=True).stdout.strip().split(",")]
    cw = max(iw, int(ih * 16 / 9 + .5)); ch = int(cw * 9 / 16 + .5)
    run(["ffmpeg", "-y", "-i", f"{ST}/{still}", "-vf", f"pad={cw}:{ch}:(ow-iw)/2:(oh-ih)/2:color=0x0b0f17", out])
    return out, cw, ch

def zp(v0, v1, n, sw, sh):
    """zoompan expressions for an eased move from view v0 to v1 over n frames on a sw x sh (16:9) source."""
    p = f"(0.5-0.5*cos(PI*min(on,{n})/{n}))"
    lerp = lambda a, b: f"({a}+({b}-{a})*{p})"
    z = f"1/{lerp(v0[2], v1[2])}"
    x = f"max(0,min(iw-iw/zoom,{lerp(v0[0], v1[0])}*iw-iw/zoom/2))"
    y = f"max(0,min(ih-ih/zoom,{lerp(v0[1], v1[1])}*ih-ih/zoom/2))"
    return f"zoompan=z='{z}':x='{x}':y='{y}':d=1:s={FW}x{FH}:fps=30"

parts = []
ONLY = os.environ.get("ONLY", "").split(",")
for c in N:
    i = c["id"]
    if ONLY != [""] and i not in ONLY:
        parts.append(f"{W}/seg/{i}_final.mp4"); continue
    a = f"{V2}/audio/{i}.wav"; D = dur(a) + 1.2
    pieces = []
    if i in CARDS:
        out = f"{W}/seg/{i}_0.mp4"
        run(["ffmpeg", "-y", "-i", f"{V2}/scenes/{i}.mp4", "-vf", f"trim=duration={D:.3f},setpts=PTS-STARTPTS,fps=30,scale=1920:1080", "-an",
             "-c:v", "h264_videotoolbox", "-b:v", "14M", "-pix_fmt", "yuv420p", out]); pieces.append(out)
    else:
        for k, s in enumerate(SHOTS[i]):
            kind, src, share, v0, v1 = s[:5]; d = D * share; n = max(1, int(d * 30))
            out = f"{W}/seg/{i}_{k}.mp4"
            if kind == "still":
                path, sw, sh = padded(src)
                inp = ["-loop", "1", "-framerate", "30", "-t", f"{d:.3f}", "-i", path]
                pre = f"scale={sw}:{sh}"
            else:
                vin, vout = s[5]; L = vout - vin; f = max(0.5, L / d)   # long waits sped up, short beats slowed at most 2x then held
                inp = ["-ss", str(vin), "-t", str(L), "-i", f"{W}/console_cast_r1.mp4"]
                pre = f"setpts=PTS/{f:.4f},fps=30,tpad=stop_mode=clone:stop_duration={d:.2f},pad=1600:900:80:0:color=0x0b0f17,scale=3840:2160"
                pv = lambda v: (0.05 + 0.9 * v[0], v[1], 0.9 * v[2]); v0, v1 = pv(v0), pv(v1)
                sw, sh = 3840, 2160
            fc = (f"[1:v]{pre},{zp(v0, v1, n, sw, sh)},format=yuva420p[app];"
                  f"[0:v][app]overlay={PX}:{PY}:shortest=1[s];"
                  f"[2:v]format=rgba,fade=in:st=0.4:d=0.6:alpha=1[l];[s][l]overlay=0:0[v]")
            run(["ffmpeg", "-y", "-loop", "1", "-framerate", "30", "-t", f"{d:.3f}", "-i", f"{V2}/assets/stage_bare.png", *inp,
                 "-loop", "1", "-framerate", "30", "-t", f"{d:.3f}", "-i", f"{V2}/assets/lower_{i}.png", "-filter_complex", fc, "-map", "[v]",
                 "-t", f"{d:.3f}", "-an", "-c:v", "h264_videotoolbox", "-b:v", "14M", "-pix_fmt", "yuv420p", out])
            pieces.append(out)
    lst = f"{W}/seg/{i}.txt"; open(lst, "w").write("".join(f"file '{p}'\n" for p in pieces))
    run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-i", a, "-filter_complex",
         f"[0:v]fps=30,fade=in:st=0:d=0.4,fade=out:st={D - 0.4:.3f}:d=0.4[v];[1:a]adelay=500|500,apad[a]", "-map", "[v]", "-map", "[a]", "-t", f"{D:.3f}",
         "-c:v", "h264_videotoolbox", "-b:v", "14M", "-pix_fmt", "yuv420p", "-c:a", "aac", "-ar", "48000", "-ac", "2", f"{W}/seg/{i}_final.mp4"])
    parts.append(f"{W}/seg/{i}_final.mp4"); print(i, round(D, 1), flush=True)
open(f"{W}/seg/all.txt", "w").write("".join(f"file '{p}'\n" for p in parts))
run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", f"{W}/seg/all.txt", "-c:v", "h264_videotoolbox", "-b:v", "12M", "-pix_fmt", "yuv420p", "-r", "30", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", f"{W}/Goal_Driven_Actuary_Demo_Walkthrough_v4.mp4"])
print("done", dur(f"{W}/Goal_Driven_Actuary_Demo_Walkthrough_v4.mp4"))
