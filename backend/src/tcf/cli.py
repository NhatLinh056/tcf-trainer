"""Command-line tools: ``tcf validate``, ``tcf import``."""

from pathlib import Path
from typing import Annotated

import typer

from tcf.config import get_settings
from tcf.content.importer import ContentError, Pack, import_packs, load_packs
from tcf.db import session_factory

app = typer.Typer(help="TCF Trainer maintenance commands.", no_args_is_help=True)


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
