"""One-off: render the current TestShort at probe frames (still mode)."""
import json
import subprocess
from pathlib import Path

props = {"seed": "kit-1", "captions": [], "width": 1080, "height": 1920,
         "seconds": 10, "fps": 30}
props_file = Path("motion/_lab_props_cur.json")
props_file.write_text(json.dumps(props))
for n in (0, 60, 150, 240, 270, 299):
    out = f"lab/out/kit/_cur_f{n}.png"
    subprocess.run(
        ["npx", "remotion", "still", "src/Root.tsx", "TestShort", out,
         "--props=" + str(props_file), "--frame=" + str(n),
         "--log=error", "--overwrite"],
        cwd="motion", check=True)
    print("rendered", n)
