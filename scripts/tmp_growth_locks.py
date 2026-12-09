"""Check current release-lock states (read-only)."""
import os
import sys

sys.path.insert(0, os.getcwd())
from pipeline.db import DB  # noqa: E402

d = DB()
for key in ["stockpile_lock_release_futurework", "stockpile_lock_release_tradewinds",
            "stockpile_lock_release_escapevelocity", "stockpile_lock_release_tentongues"]:
    v = d.setting(key)
    print(key, "=", str(v)[:140])
