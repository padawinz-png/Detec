"""Builds the self-contained intro scene player (tools/intro/intro.template.html + game art -> one HTML file).

    python3 tools/intro/build_intro.py app/src/main/assets out/intro.html
"""
import base64, sys, pathlib
assets, out = pathlib.Path(sys.argv[1]), pathlib.Path(sys.argv[2])
here = pathlib.Path(__file__).parent
html = (here / "intro.template.html").read_text()
office = here / "office_intro.png"           # office art without the painted-on window rain and the desk bottle
if not office.exists():
    office = assets / "office.png"
for key, f in {"OFFICE": office, "DET": "detective.png", "NEAR": "near.png", "FAR": "far.png", "CAR": "car.png"}.items():
    html = html.replace(f"__{key}__", "data:image/png;base64," + base64.b64encode((f if isinstance(f, pathlib.Path) else assets / f).read_bytes()).decode())
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(html)
print(out, len(html) // 1024, "KB")
