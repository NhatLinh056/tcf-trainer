"""Command-line tools: ``tcf validate``, ``tcf import``, ``tcf voices``, ``tcf audio``."""

import subprocess
import sys
from pathlib import Path
from typing import Annotated

import typer

from tcf.config import get_settings
from tcf.content.importer import ContentError, Pack, import_packs, load_packs
from tcf.db import session_factory

app = typer.Typer(help="TCF Trainer maintenance commands.", no_args_is_help=True)
voices_app = typer.Typer(help="Piper voice models.", no_args_is_help=True)
audio_app = typer.Typer(help="Generated audio.", no_args_is_help=True)
app.add_typer(voices_app, name="voices")
app.add_typer(audio_app, name="audio")


DirArg = Annotated[Path | None, typer.Argument(help="Content directory (default: settings).")]


def _load(content_dir: Path) -> list[Pack]:
    try:
        return load_packs(content_dir)
    except ContentError as exc:
        for error in exc.errors:
            typer.echo(error, err=True)
        typer.echo(f"{len(exc.errors)} problem(s) found.", err=True)
        raise typer.Exit(1) from exc


@app.command()
def validate(content_dir: DirArg = None) -> None:
    """Check every content pack without touching the database."""
    packs = _load(content_dir or get_settings().content_dir)
    total = sum(len(p.items) for p in packs)
    typer.echo(f"OK: {len(packs)} pack(s), {total} item(s).")


@app.command("import")
def import_cmd(content_dir: DirArg = None) -> None:
    """Validate and import the content packs into the database."""
    packs = _load(content_dir or get_settings().content_dir)
    with session_factory()() as session:
        report = import_packs(session, packs)
        session.commit()
    typer.echo(
        f"Imported: {report.created} created, {report.updated} updated, "
        f"{report.deactivated} deactivated."
    )


@voices_app.command("download")
def voices_download() -> None:
    """Download the Piper models listed in tcf.audio.voices into the voices directory."""
    from tcf.audio.voices import MODELS

    voices_dir = get_settings().voices_dir
    voices_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [sys.executable, "-m", "piper.download_voices", "--data-dir", str(voices_dir), *MODELS],
        check=True,
    )
    typer.echo(f"Voices ready in {voices_dir}.")


@audio_app.command("build")
def audio_build() -> None:
    """Generate missing audio for listening, dictation and vocabulary."""
    from tcf.audio.builder import build_audio
    from tcf.audio.synth import PiperSynthesizer

    settings = get_settings()
    with session_factory()() as session:
        report = build_audio(session, PiperSynthesizer(settings.voices_dir), settings.audio_dir)
        session.commit()
    typer.echo(f"Audio: {report.generated} generated, {report.skipped} already present.")
