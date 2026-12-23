"""Cloud container boot script: fetch media archive, migrate DB, seed content, start API."""

import os
import tarfile
import tempfile
import urllib.request
from pathlib import Path

import uvicorn
from alembic.config import Config
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from alembic import command
from tcf.config import get_settings
from tcf.content.importer import import_packs, load_packs
from tcf.content.models import Question
from tcf.db import engine_for


def _safe_extract_tar(archive: Path, dest: Path) -> None:
    root = dest.resolve()
    with tarfile.open(archive, "r:gz") as tf:
        for member in tf.getmembers():
            target = (dest / member.name).resolve()
            if not target.is_relative_to(root):
                raise RuntimeError(f"Unsafe archive member path: {member.name}")
        tf.extractall(dest, filter="data")


def _ensure_media(media_url: str | None, data_dir: Path) -> None:
    if not media_url:
        return
    data_dir.mkdir(parents=True, exist_ok=True)
    marker = data_dir / ".media_ready"
    if marker.is_file() and (data_dir / "audio").is_dir():
        print(f"[boot] Media already present at {data_dir}")
        return
    print(f"[boot] Downloading media archive from {media_url} ...")
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / "tcf-media.tar.gz"
        req = urllib.request.Request(
            media_url, headers={"User-Agent": "tcf-trainer-deploy/1.0"}
        )
        with urllib.request.urlopen(req, timeout=300) as resp, archive.open("wb") as out:
            while chunk := resp.read(1024 * 1024):
                out.write(chunk)
        print("[boot] Extracting media archive ...")
        _safe_extract_tar(archive, data_dir)
    marker.write_text("ok\n", encoding="utf-8")
    print("[boot] Media ready.")


def _run_migrations() -> None:
    print("[boot] Running Alembic migrations ...")
    cfg = Config("alembic.ini")
    command.upgrade(cfg, "head")


def _seed_content_if_needed() -> None:
    settings = get_settings()
    engine = engine_for(settings.database_url)
    force = os.environ.get("TCF_AUTO_IMPORT", "").lower() in ("1", "true", "yes")
    with Session(bind=engine) as session:
        count = int(session.scalar(select(func.count(Question.id))) or 0)
        if count == 0 or force:
            print(f"[boot] Importing content from {settings.content_dir} (existing={count}) ...")
            packs = load_packs(settings.content_dir, [])
            report = import_packs(session, packs)
            session.commit()
            print(
                f"[boot] Content imported: created={report.created} "
                f"updated={report.updated} deactivated={report.deactivated}"
            )
        else:
            print(f"[boot] Content already seeded ({count} questions).")


def main() -> None:
    settings = get_settings()
    _ensure_media(settings.media_url, settings.data_dir)
    _run_migrations()
    _seed_content_if_needed()
    port = int(os.environ.get("PORT", "7860"))
    print(f"[boot] Starting uvicorn on 0.0.0.0:{port} (multi_user={settings.multi_user})")
    uvicorn.run("tcf.main:app", host="0.0.0.0", port=port)


if __name__ == "__main__":
    main()
