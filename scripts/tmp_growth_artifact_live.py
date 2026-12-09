"""With the fix live, does restore() now find the hello files? Dry test of _artifact_file
against the real run (read-only gh api calls, no download of the zip bodies: we stop at
listing artifacts). This script only verifies the name now matches."""
import os
import sys

sys.path.insert(0, os.getcwd())
from pipeline.db import DB  # noqa: E402
from pipeline.retry import _api  # noqa: E402

arts = _api("repos/{owner}/{repo}/actions/runs/46569095894/artifacts?per_page=100")
names = [(a["name"], a["expired"]) for a in arts.get("artifacts", [])]
print("artifacts on run 46569095894:", names)
need = "words-tentongues-46569095894"
print("needed name present and unexpired:", any(n == need and not e for n, e in names))
