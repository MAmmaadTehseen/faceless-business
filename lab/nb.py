"""lab/nb.py: run lab/kit/build.py with nvm's node on PATH. Usage: .venv/bin/python lab/nb.py <build args>"""
import glob
import os
import runpy
import sys

node = sorted(glob.glob(os.path.expanduser("~/.nvm/versions/node/v22*/bin")))[-1]
os.environ["PATH"] = node + os.pathsep + os.environ.get("PATH", "")
sys.argv = ["lab/kit/build.py"] + sys.argv[1:]
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "kit"))
runpy.run_path(os.path.join(os.path.dirname(__file__), "kit", "build.py"), run_name="__main__")
