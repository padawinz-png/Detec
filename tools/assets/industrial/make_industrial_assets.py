"""Builds the industrial street: near.png, front.png, far.png and scene.json in <out>/industrial/.

    python3 tools/assets/industrial/make_industrial_assets.py app/src/main/assets

scene.json starts as a copy of the neon street's scene.json (sprite sizes, bus, cars...) with the
industrial street's own doors, lamps, manholes and signs on top. The game loads it when the debug
menu's "Industrial street" switch is on.
"""
import json
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import street_industrial as si  # noqa: E402

g = si.g
SEED = 66


def main(assets):
    out = os.path.join(assets, "industrial")
    os.makedirs(out, exist_ok=True)
    near, front, meta = si.render(SEED)
    Image.fromarray(g.render_far(SEED + 3)).save(os.path.join(out, "far.png"))
    Image.fromarray(near, "RGBA").save(os.path.join(out, "near.png"))
    Image.fromarray(front, "RGBA").save(os.path.join(out, "front.png"))
    with open(os.path.join(assets, "scene.json")) as f:
        scene = json.load(f)
    scene.update({k: meta[k] for k in ("world_w", "height", "walk_top", "curb_top", "road_top", "feet_y", "lamps",
                                       "signs", "doors", "manholes", "manhole_y", "alley", "office_door")})
    with open(os.path.join(out, "scene.json"), "w") as f:
        json.dump(scene, f, indent=2)
    print("industrial street written to", out)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "app/src/main/assets")
