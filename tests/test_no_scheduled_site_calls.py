"""Vercel CPU rules (AGENTS.md): nothing scheduled may call the dashboard or the hub, except the
token-protected POST /api/revalidate in pipeline/site_cache.py (it renders nothing).

Vercel paused the account on 2026-12-12 because two workflows called /api/warm, which rendered 23+
pages per call. This test fails when a workflow, the ops scheduler, the pipeline or a script makes
an HTTP request to either site. Links inside captions, comments and messages are fine: only lines
that make a request are checked. A new scheduled call needs a CPU estimate and the owner's OK first;
then add it to ALLOWED with the reason.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOSTS = re.compile(r"faceless\.ammaad\.online|hub\.ammaad\.online|[\w-]+\.vercel\.app")
# Things that send an HTTP request, in Python, shell and YAML steps.
REQUEST = re.compile(r"\b(requests|httpx2?|session|urllib\.request|aiohttp)\.\w+\(|\burlopen\(|\bcurl\b|\bwget\b|\bfetch\(|\bhttp\.request\(|Invoke-WebRequest")
ALLOWED = {
    # The one permitted caller: POSTs /api/revalidate only (checked below).
    "pipeline/site_cache.py",
}
TEXT = {".py", ".sh", ".yml", ".yaml", ".js", ".mjs", ".ts", ".toml", ".cfg", ".env", ".example", ""}


def _files():
    for folder in (".github/workflows", "ops", "pipeline", "scripts"):
        for path in sorted((ROOT / folder).rglob("*")):
            if path.is_file() and "__pycache__" not in path.parts and path.suffix in TEXT:
                yield path


def _site_names(text: str) -> set[str]:
    """Constants that hold a site address (SITE = "https://hub..."), so `requests.get(SITE + ...)` is caught too."""
    return {m.group(1) for m in re.finditer(r"""^\s*([A-Za-z_]\w*)\s*=\s*f?["']https?://(?:%s)""" % HOSTS.pattern, text, re.M)}


def _problems(path: Path) -> list[str]:
    rel = path.relative_to(ROOT).as_posix()
    text = path.read_text(errors="ignore")
    if not HOSTS.search(text):
        return []
    names = _site_names(text)
    name_use = re.compile(r"\b(%s)\b" % "|".join(map(re.escape, names))) if names else None
    found = []
    for number, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith(("#", "//")):
            continue
        if REQUEST.search(line) and (HOSTS.search(line) or (name_use and name_use.search(line))):
            found.append(f"{rel}:{number}: {line.strip()[:120]}")
    return found


def test_nothing_scheduled_calls_the_sites():
    problems = [p for path in _files() if path.relative_to(ROOT).as_posix() not in ALLOWED for p in _problems(path)]
    assert not problems, "These lines request the dashboard or the hub (see Vercel CPU rules in AGENTS.md):\n" + "\n".join(problems)


def test_workflows_and_scheduler_never_name_the_sites_in_commands():
    """Workflows and the ops scheduler have no reason to hold a site address outside a comment."""
    problems = []
    for folder in (".github/workflows", "ops"):
        for path in sorted((ROOT / folder).rglob("*")):
            if not path.is_file() or "__pycache__" in path.parts or path.suffix not in TEXT:
                continue
            for number, line in enumerate(path.read_text(errors="ignore").splitlines(), 1):
                if HOSTS.search(line) and not line.lstrip().startswith("#"):
                    problems.append(f"{path.relative_to(ROOT).as_posix()}:{number}: {line.strip()[:120]}")
    assert not problems, "\n".join(problems)


def test_site_cache_only_calls_revalidate():
    text = (ROOT / "pipeline/site_cache.py").read_text()
    calls = [line.strip() for line in text.splitlines() if REQUEST.search(line) and not line.lstrip().startswith("#")]
    assert calls and all("requests.post(" in c and "/api/revalidate" in c for c in calls), calls
    assert "requests.get(" not in text


def test_the_warm_up_route_is_gone():
    assert not (ROOT / "dashboard/src/app/api/warm").exists()
    for path in _files():
        if path.name == "site_cache.py":
            continue
        assert "/api/warm" not in path.read_text(errors="ignore"), path


def test_the_check_catches_a_real_call(tmp_path):
    bad = tmp_path / "x.py"
    bad.write_text('SITE = "https://hub.ammaad.online"\n\ndef f():\n    return requests.get(f"{SITE}/a/x")\n')
    text = bad.read_text()
    assert _site_names(text) == {"SITE"}
    lines = [l for l in text.splitlines() if REQUEST.search(l) and re.search(r"\bSITE\b", l)]
    assert len(lines) == 1
