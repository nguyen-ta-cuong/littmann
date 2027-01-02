"""Says at which second of a take something changes in a part of the window, such as the number in "Launch 2 of 3".

The film cuts on such moments, and they are others each time that a take is filmed. What it prints are the seconds for
`time` in plan.mjs. It takes ffmpeg and numpy:

    build/tools/python/bin/python3 site/film/shoot/moments.py TAKE.mov X Y WIDTH HEIGHT [FROM TO [LIMIT]]
    build/tools/python/bin/python3 site/film/shoot/moments.py TAKE.mov line [FROM TO]

The place is in points of the window, as in the script of a take. LIMIT is how much has to change, from 0 to 255.
With `line` it says when the thin line around the circle of the tab Launch is brightest, which comes slowly.
"""
import subprocess
import sys

import numpy as np

take, what = sys.argv[1], sys.argv[2:]
line = what[0] == "line"
# Where the circle is without the sidebar on the left, how far out its line lies, and how long that takes to breathe.
MIDDLE_X, MIDDLE_Y, OUT, BREATH = 431.5, 393.0, 185.0, 0.9
place, rest = ((MIDDLE_X - 204, MIDDLE_Y - 204, 408, 408), what[1:]) if line else ([float(n) for n in what[:4]], what[4:])
# The takes have two pixels for each point.
x, y, wide, high = (int(n * 2) for n in place)
first, last = (round(float(n) * 60) for n in rest[:2]) if len(rest) > 1 else (0, 10**9)
limit = float(rest[2]) if len(rest) > 2 else 2.0
# The same pictures as those of `shoot.sh frames`. Of the line, its red is enough.
wanted = f"fps=60,select=between(n\\,{first}\\,{last}),crop={wide}:{high}:{x}:{y},format=" + ("gbrp,extractplanes=r" if line else "gray")
raw = subprocess.run(["ffmpeg", "-v", "error", "-i", take, "-vf", wanted, "-fps_mode", "passthrough", "-f", "rawvideo", "-pix_fmt", "gray", "-"], check=True, capture_output=True).stdout
shots = np.frombuffer(raw, np.uint8).reshape(-1, high, wide)
if line:
    # Cells swim in front of a part of it, so the median of all directions counts, and in each direction the brightest place near the line.
    turn, far = np.linspace(0, 2 * np.pi, 360, endpoint=False), np.arange(OUT - 7, OUT + 9, 0.5) * 2
    across, down = ((wide / 2 + np.outer(f(turn), far)).round().astype(int) for f in (np.cos, np.sin))
    light = np.median(shots[:, down, across].max(2), 1).astype(float)
    seconds = (first + np.arange(len(light))) / 60
    # The beginning of the wave that fits best.
    begin = max(np.arange(0, BREATH, 0.005), key=lambda b: np.cos((seconds - b) * 2 * np.pi / BREATH) @ (light - light.mean()))
    print(" ".join(f"{b:.2f}" for b in np.arange(begin, seconds[-1], BREATH) if b >= seconds[0]))
else:
    for i, much in enumerate(np.abs(np.diff(shots.astype(np.int16), axis=0)).mean((1, 2))):
        if much > limit:
            print(f"{(first + i + 1) / 60:.3f}  {much:.1f}")
