"""Stockpile storage on the owner's home server (reached over Tailscale), with the same
interface stockpile/release_banked use for Google Drive: space, folder, upload, download,
release, delete_folder. Ids are paths under HOMELAB_STOCKPILE_ROOT.

Env: HOMELAB_SSH_HOST (default 100.90.201.126), HOMELAB_SSH_USER (ammaad), HOMELAB_SSH_KEY_FILE,
HOMELAB_STOCKPILE_ROOT (/mnt/data/stockpile). HOMELAB_LOCAL=1 uses the filesystem directly
(when running on the server itself). STOCKPILE_BACKEND=homelab selects this store for banking.
"""
from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import time
from pathlib import Path

from .drive import DriveFull, digest

FLOOR = 20 * 1024**3  # keep the data disk from filling

PREFIX = "homelab:"  # media_url/media_key/thumbnail references into this store


def is_key(value) -> bool:
    """True for `homelab:<key>` references written since Supabase Storage was retired (2026-11-30)."""
    return isinstance(value, str) and value.startswith(PREFIX)


def key_of(value) -> str:
    """Store-relative key of a `homelab:<key>` reference."""
    return value[len(PREFIX):]


def ref(key: str) -> str:
    return PREFIX + key


def store() -> "HomelabStore":
    """The media store: Short copies (`media/<YYYYMMDD>/<file>`), YouTube queue files
    (`youtube-queue/<id>/<file>`) and pending thumbnails (`thumbs/<video id>.jpg`) live on the
    home server instead of Supabase Storage (free plan ran out; database rows stay in Supabase)."""
    if os.getenv('HOMELAB_OFFLINE') == '1':   # the workflow found the server down: do not spend 15 minutes per file on retries
        raise RuntimeError('home-server media store is offline')
    return HomelabStore()


def backend_for(metadata=None):
    """Store for an existing checkpoint (its recorded backend) or for new banking (env)."""
    name = (metadata or {}).get('backend') if metadata is not None else os.getenv('STOCKPILE_BACKEND', 'drive')
    if name == 'homelab':
        return HomelabStore()
    from .drive import Drive
    return Drive()


class HomelabStore:
    backend = 'homelab'

    def __init__(self, host=None, user=None, key=None, root=None, local=None):
        self.host = host or os.getenv('HOMELAB_SSH_HOST', '100.90.201.126')
        self.user = user or os.getenv('HOMELAB_SSH_USER', 'ammaad')
        self.key = key or os.getenv('HOMELAB_SSH_KEY_FILE')
        self.root = root or os.getenv('HOMELAB_STOCKPILE_ROOT', '/mnt/data/stockpile')
        self.local = os.getenv('HOMELAB_LOCAL') == '1' if local is None else local

    # ---- transport ----
    # Connection failures retry on an exponential ladder instead of the old 15/30/45 s: the
    # 2026-12-01 tailnet blip (~85 min, 10 dead bank runs, a broken sync release and 5
    # unrecoverable publication rows) outlasted it, but its last ~20 min also killed the
    # 12:15 sync minutes after the store came back - a longer ladder carries callers across
    # the common short blips and the tail end of long ones. Worst case ~5 attempts over
    # ~14 min of waits, well inside every caller's job timeout (45-350 min).
    RETRY_WAITS = (15, 60, 180, 600)

    def _ssh_args(self):
        args = ['-o', 'BatchMode=yes', '-o', 'StrictHostKeyChecking=accept-new', '-o', 'ConnectTimeout=20',
                '-o', 'ServerAliveInterval=30']
        if self.key:
            args += ['-o', 'IdentitiesOnly=yes', '-i', self.key]
        return args

    def _wait(self, attempt):
        if attempt < len(self.RETRY_WAITS):
            time.sleep(self.RETRY_WAITS[attempt])

    def _run(self, command):
        if self.local:
            return subprocess.run(['bash', '-c', command], check=True, capture_output=True, text=True).stdout
        last = None
        for attempt in range(len(self.RETRY_WAITS) + 1):
            try:
                done = subprocess.run(['ssh', *self._ssh_args(), f'{self.user}@{self.host}', command],
                                      capture_output=True, text=True, timeout=600)
            except subprocess.TimeoutExpired:  # a hung connection is as retriable as a refused one
                last, done = 'timed out', None
                self._wait(attempt)
                continue
            if done.returncode == 0:
                return done.stdout
            # 255 is ssh's own connection failure (tailnet path still settling); command errors fail at once.
            if done.returncode != 255 or attempt == len(self.RETRY_WAITS):
                raise RuntimeError(f'homelab ssh failed ({done.returncode}): {done.stderr.strip()[-300:]}')
            last = f'exit {done.returncode}: {done.stderr.strip()[-120:]}'
            self._wait(attempt)
        raise RuntimeError(f'homelab ssh failed: {last}')

    def _copy(self, src, dst, to_remote):
        if self.local:
            Path(dst).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
            return
        # OpenSSH 9+ scp uses SFTP: the remote path is taken literally, so it must not be shell-quoted.
        if to_remote:
            # scp/SFTP creates no intermediate directories: uploading into a fresh
            # `youtube-queue/<id>/` or `media/<YYYYMMDD>/` path failed with
            # "dest open ...: No such file or directory" until the parent existed.
            self._run(f'mkdir -p {shlex.quote(os.path.dirname(str(dst)))}')
        remote = f'{self.user}@{self.host}:{dst if to_remote else src}'
        pair = [str(src), remote] if to_remote else [remote, str(dst)]
        # scp reuses the connection-failure ladder: a dropped tailnet path mid-transfer is
        # the common blip (the 12:15 sync release died here with no backoff between attempts).
        # Non-connection scp errors are retried too - the destination is a .part file that
        # mv turns atomic only on success, so a partial copy never becomes visible media.
        for attempt in range(len(self.RETRY_WAITS) + 1):
            try:
                subprocess.run(['scp', '-q', *self._ssh_args(), *pair], check=True, timeout=4 * 3600)
                return
            except (subprocess.CalledProcessError, subprocess.TimeoutExpired):
                if attempt == len(self.RETRY_WAITS):
                    raise
                self._wait(attempt)

    def _inside(self, path):
        p = os.path.normpath(str(path))
        if not (p == self.root or p.startswith(self.root.rstrip('/') + '/')):
            raise RuntimeError('Unsafe stockpile path')
        return p

    # ---- Drive-compatible interface ----
    def space(self, required=0):
        avail = int(self._run(f'mkdir -p {shlex.quote(self.root)} && df -B1 --output=avail {shlex.quote(self.root)} | tail -1').strip())
        total = int(self._run(f'df -B1 --output=size {shlex.quote(self.root)} | tail -1').strip())
        if avail - required < FLOOR:
            raise DriveFull('Homelab stockpile reserve reached; banking stopped (keep 20 GiB free)')
        return {'used': total - avail, 'limit': total}

    def folder(self, name, parent=None):
        if '/' in name or name in ('', '.', '..'):
            raise ValueError('Invalid folder name')
        path = self._inside(f'{parent or self.root}/{name}')
        self._run(f'mkdir -p {shlex.quote(path)}')
        return path

    def upload(self, path, parent):
        path = Path(path)
        # Content-addressed name: two files with the same basename never overwrite each other.
        target = self._inside(f'{parent}/{digest(path)[:12]}-{path.name}')
        tmp = target + '.part'
        self._copy(path, tmp, True)
        self._run(f'mv -f {shlex.quote(tmp)} {shlex.quote(target)}')
        return target

    def download(self, key, target, checksum):
        target = Path(target)
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(target.name + '.download')
        try:
            self._copy(self._inside(key), temporary, False)
            if digest(temporary) != checksum:
                raise RuntimeError('Homelab download checksum mismatch')
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)
        return target

    def release(self, folder_id, root):
        folder_id = self._inside(folder_id)
        dest = self._inside(f'{root}/released')
        self._run(f'mkdir -p {shlex.quote(dest)} && mv -n {shlex.quote(folder_id)} {shlex.quote(dest)}/ 2>/dev/null || true')

    def delete_folder(self, folder_id):
        folder_id = self._inside(folder_id)
        if folder_id == os.path.normpath(self.root):
            raise RuntimeError('Refusing to delete the stockpile root')
        self._run(f'rm -rf -- {shlex.quote(folder_id)}')

    # ---- media store (Supabase Storage replacement) ----
    def media_root(self):
        """Media keys live directly under the root: media/, youtube-queue/, thumbs/."""
        return self._inside(self.root)

    def put_media(self, key: str, path) -> str:
        """Copy a local file under the media root; returns the store-relative key."""
        key = key.lstrip('/')
        if key == '' or '..' in Path(key).parts:
            raise ValueError('Invalid media key')
        target = self._inside(f'{self.media_root()}/{key}')
        tmp = target + '.part'
        self._copy(Path(path), tmp, True)
        self._run(f'mv -f {shlex.quote(tmp)} {shlex.quote(target)}')
        return key

    def get_media(self, key: str, target) -> Path:
        """Download a media key to a local path (parents created)."""
        target = Path(target)
        target.parent.mkdir(parents=True, exist_ok=True)
        temporary = target.with_name(target.name + '.part')
        try:
            self._copy(self._inside(f'{self.media_root()}/{key.lstrip("/")}'), temporary, False)
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)
        return target

    def delete_media(self, keys) -> int:
        """Remove media keys (missing files are fine); returns how many were deleted.
        One shell round trip for the whole batch: sync prunes up to 200 objects per run."""
        paths = []
        for key in keys:
            key = str(key).lstrip('/')
            if key == '' or '..' in Path(key).parts:
                continue
            paths.append(shlex.quote(self._inside(f'{self.media_root()}/{key}')))
        if not paths:
            return 0
        listing = ' '.join(paths)
        out = self._run(f'c=0; for p in {listing}; do [ -e "$p" ] && c=$((c+1)); rm -rf -- "$p"; done; echo $c')
        try:
            return int(out.strip().splitlines()[-1] or 0)
        except ValueError:
            return 0

    def has_media(self, key: str) -> bool:
        return self._run(f'test -e {shlex.quote(self._inside(f"{self.media_root()}/{str(key).lstrip('/')}"))} && echo yes || echo no').strip() == 'yes'
