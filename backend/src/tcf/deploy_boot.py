"""Cloud container boot script: fetch media archive, migrate DB, seed content, start API."""

import hashlib
import os
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

import uvicorn
from alembic.config import Config
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from alembic import command
from tcf.audio.builder import link_existing_audio
from tcf.config import get_settings
from tcf.content.importer import import_packs, load_packs
from tcf.content.models import Question
from tcf.db import engine_for
from tcf.spaces import sync_audio_keys_to_all_spaces

_LOG_STEP_BYTES = 10 * 1024 * 1024


def _log(msg: str) -> None:
    print(f"[boot] {msg}", flush=True)


def _safe_extract_tar(archive: Path, dest: Path) -> None:
    root = dest.resolve()
    with tarfile.open(archive, "r:gz") as tf:
        for member in tf.getmembers():
            target = (dest / member.name).resolve()
            if not target.is_relative_to(root):
                raise RuntimeError(f"Unsafe archive member path: {member.name}")
        tf.extractall(dest, filter="data")


def _download_with_progress(url: str, dest: Path) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": "tcf-trainer-deploy/1.0"})
    started = time.monotonic()
    downloaded = 0
    next_report = _LOG_STEP_BYTES
    with urllib.request.urlopen(req, timeout=180) as resp, dest.open("wb") as out:
        total_raw = resp.headers.get("Content-Length")
        total_mb = int(total_raw) / 1_048_576 if total_raw and total_raw.isdigit() else None
        while chunk := resp.read(512 * 1024):
            out.write(chunk)
            downloaded += len(chunk)
            if downloaded >= next_report:
                dl_mb = downloaded / 1_048_576
                if total_mb is not None:
                    _log(f"Downloaded {dl_mb:.1f} / {total_mb:.1f} MB")
                else:
                    _log(f"Downloaded {dl_mb:.1f} MB")
                next_report += _LOG_STEP_BYTES
    elapsed = time.monotonic() - started
    _log(f"Download finished: {downloaded / 1_048_576:.1f} MB in {elapsed:.1f}s")


def _ensure_media(media_url: str | None, data_dir: Path) -> None:
    if not media_url:
        return
    data_dir.mkdir(parents=True, exist_ok=True)
    marker = data_dir / ".media_ready"
    if marker.is_file() and (data_dir / "audio").is_dir():
        _log(f"Media already present at {data_dir}")
        return
    _log(f"Downloading media archive from {media_url} ...")
    with tempfile.TemporaryDirectory(dir=data_dir) as tmp:
        archive = Path(tmp) / "tcf-media.tar.gz"
        for attempt in (1, 2):
            try:
                _download_with_progress(media_url, archive)
                break
            except (urllib.error.URLError, TimeoutError, OSError) as exc:
                if attempt == 2:
                    raise
                _log(f"Download attempt {attempt} failed ({exc}); retrying in 2s ...")
                time.sleep(2)
        t_extract = time.monotonic()
        _log("Extracting media archive ...")
        _safe_extract_tar(archive, data_dir)
        _log(f"Extraction finished in {time.monotonic() - t_extract:.1f}s")
    marker.write_text("ok\n", encoding="utf-8")
    _log("Media ready.")


def _run_migrations() -> None:
    started = time.monotonic()
    _log("Running Alembic migrations ...")
    cfg = Config("alembic.ini")
    command.upgrade(cfg, "head")
    _log(f"Migrations finished in {time.monotonic() - started:.1f}s")


def content_fingerprint(content_dir: Path) -> str:
    """Hash of every content pack, to notice that a deployment ships new content."""
    digest = hashlib.sha256()
    for path in sorted(content_dir.glob("*/*.yaml")):
        digest.update(path.relative_to(content_dir).as_posix().encode())
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def _seed_content_if_needed() -> None:
    """Import the packs on first boot and whenever they changed since the last import.

    The fingerprint lives in the database because the container's disk is wiped on every
    restart; without it each wake-up of a sleeping free instance would import again.
    """
    settings = get_settings()
    engine = engine_for(settings.database_url)
    force = os.environ.get("TCF_AUTO_IMPORT", "").lower() in ("1", "true", "yes")
    fingerprint = content_fingerprint(settings.content_dir)
    with Session(bind=engine) as session:
        session.execute(text(
            "CREATE TABLE IF NOT EXISTS public.deploy_state "
            "(key text PRIMARY KEY, value text NOT NULL)"
        ))
        imported = session.scalar(
            text("SELECT value FROM public.deploy_state WHERE key = 'content'"))
        count = int(session.scalar(select(func.count(Question.id))) or 0)
        if count == 0 or force or imported != fingerprint:
            started = time.monotonic()
            _log(f"Importing content from {settings.content_dir} (existing={count}) ...")
            packs = load_packs(settings.content_dir, [])
            report = import_packs(session, packs)
            session.execute(text(
                "INSERT INTO public.deploy_state (key, value) VALUES ('content', :v) "
                "ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value"
            ), {"v": fingerprint})
            session.commit()
            _log(
                f"Content imported in {time.monotonic() - started:.1f}s: "
                f"created={report.created} updated={report.updated} "
                f"deactivated={report.deactivated}"
            )
        else:
            session.commit()
            _log(f"Content is up to date ({count} questions).")


def _link_audio_keys() -> None:
    settings = get_settings()
    engine = engine_for(settings.database_url)
    started = time.monotonic()
    with Session(bind=engine) as session:
        updated = link_existing_audio(session, settings.audio_dir)
        if updated:
            session.commit()
    _log(f"Audio keys linked in {time.monotonic() - started:.1f}s: updated={updated}")
    if settings.multi_user:
        synced = sync_audio_keys_to_all_spaces(engine)
        if synced:
            _log(f"Audio keys synced to {synced} existing learner space(s).")


def main() -> None:
    settings = get_settings()
    _ensure_media(settings.media_url, settings.data_dir)
    _run_migrations()
    _seed_content_if_needed()
    _link_audio_keys()
    port = int(os.environ.get("PORT", "7860"))
    _log(f"Starting uvicorn on 0.0.0.0:{port} (multi_user={settings.multi_user})")
    uvicorn.run("tcf.main:app", host="0.0.0.0", port=port)


if __name__ == "__main__":
    main()
