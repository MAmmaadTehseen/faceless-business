"""All tests use disposable SQLite, even when local production config exists."""
import os
os.environ["PYTHON_DOTENV_DISABLED"] = "1"

import pytest


@pytest.fixture(autouse=True)
def isolated_database(monkeypatch, tmp_path):
    # Import first: common loads config once. Override it for every test afterward.
    import pipeline.db
    from pipeline.publish import youtube
    monkeypatch.setattr(youtube, "_auth_failed", set())
    monkeypatch.setenv('DB_BACKEND', 'sqlite')
    monkeypatch.setattr(pipeline.db, 'DATA_DIR', tmp_path)
    import os
    for name in list(os.environ):
        if name in ('SUPABASE_SERVICE_KEY','ANTHROPIC_API_KEY','LUNAROUTE_API_KEY','LLM_PROVIDER','LUNAROUTE_BASE_URL','ANTHROPIC_AUTH_TOKEN','ANTHROPIC_BASE_URL','YT_CLIENT_SECRET','GDRIVE_REFRESH_TOKEN','GH_TOKEN','GITHUB_TOKEN') or name.startswith(('YT_REFRESH_TOKEN','IG_ACCESS_TOKEN','META_ACCESS_TOKEN')):
            monkeypatch.delenv(name, raising=False)

    import socket
    import requests
    import httpx
    import httpx2
    import subprocess
    original_run = subprocess.run
    def offline(*args, **kwargs):
        raise AssertionError('External network access is disabled in tests')
    def local_process(args, *other, **kwargs):
        # ssh/scp reach the home-server media/stockpile store; tests use HomelabStore(local=True) only.
        if isinstance(args, (list, tuple)) and str(args[0]).split('/')[-1] in ('gh','curl','wget','ssh','scp'):
            raise AssertionError('External CLI access is disabled in tests')
        return original_run(args, *other, **kwargs)
    monkeypatch.setattr(socket.socket, 'connect', offline)
    monkeypatch.setattr(socket.socket, 'connect_ex', offline)
    monkeypatch.setattr(requests.sessions.Session, 'request', offline)
    monkeypatch.setattr(httpx.Client, 'send', offline)
    monkeypatch.setattr(httpx2.Client, 'send', offline)
    monkeypatch.setattr(httpx.AsyncClient, 'send', offline)
    monkeypatch.setattr(httpx2.AsyncClient, 'send', offline)
    monkeypatch.setattr(subprocess, 'run', local_process)


@pytest.fixture(autouse=True)
def no_search_demand_network(monkeypatch):
    """YouTube autocomplete is live HTTP; tests never touch it (test_search_demand stubs requests itself)."""
    import pipeline.search_demand as sd
    monkeypatch.setattr(sd, "_cache", {})
    monkeypatch.setattr(sd.requests, "get", lambda *a, **k: (_ for _ in ()).throw(ConnectionError("network disabled in tests")))
