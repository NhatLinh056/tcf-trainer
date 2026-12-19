"""Command-line tools: ``tcf validate``, ``tcf import``, ``tcf voices``, ``tcf audio``."""

import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING, Annotated

import typer

from tcf.config import get_settings
from tcf.content.importer import ContentError, Pack, import_packs, load_packs
from tcf.db import session_factory

if TYPE_CHECKING:
    from sqlalchemy.orm import Session

    from tcf.sources.lexicon import Lexicon

app = typer.Typer(help="TCF Trainer maintenance commands.", no_args_is_help=True)
voices_app = typer.Typer(help="Piper voice models.", no_args_is_help=True)
audio_app = typer.Typer(help="Generated audio.", no_args_is_help=True)
app.add_typer(voices_app, name="voices")
app.add_typer(audio_app, name="audio")
lexicon_app = typer.Typer(help="Word levels from Lexique and FLELex.", no_args_is_help=True)
tag_app = typer.Typer(help="Estimate CEFR levels of texts.", no_args_is_help=True)
app.add_typer(lexicon_app, name="lexicon")
app.add_typer(tag_app, name="tag")
items_app = typer.Typer(help="Statistics on how questions are answered.", no_args_is_help=True)
app.add_typer(items_app, name="items")
sources_app = typer.Typer(help="Open data sources (official dumps only).", no_args_is_help=True)
app.add_typer(sources_app, name="sources")


DirArg = Annotated[Path | None, typer.Argument(help="Content directory (default: settings).")]
LocalOpt = Annotated[
    list[Path] | None,
    typer.Option("--local", help="Git-ignored content directory (any licence). Repeatable; "
                                 "default: settings.local_content_dir when it exists."),
]


def _load(content_dir: Path | None, local: list[Path] | None) -> list[Pack]:
    settings = get_settings()
    if local is None:
        local = [settings.local_content_dir] if settings.local_content_dir.is_dir() else []
    try:
        return load_packs(content_dir or settings.content_dir, local)
    except ContentError as exc:
        for error in exc.errors:
            typer.echo(error, err=True)
        typer.echo(f"{len(exc.errors)} problem(s) found.", err=True)
        raise typer.Exit(1) from exc


@app.command()
def validate(content_dir: DirArg = None, local: LocalOpt = None) -> None:
    """Check every content pack without touching the database."""
    packs = _load(content_dir, local)
    total = sum(len(p.items) for p in packs)
    typer.echo(f"OK: {len(packs)} pack(s), {total} item(s).")


@app.command()
def check(content_dir: DirArg = None, local: LocalOpt = None) -> None:
    """Content rules beyond the schema: evidence, reused texts, answer-length bias."""
    from tcf.content.check import check_packs

    report = check_packs(_load(content_dir, local))
    for warning in report.warnings:
        typer.echo(f"warning: {warning}")
    for error in report.errors:
        typer.echo(f"error: {error}", err=True)
    if report.errors:
        typer.echo(f"{len(report.errors)} error(s).", err=True)
        raise typer.Exit(1)
    typer.echo(f"OK: {len(report.warnings)} warning(s).")


@app.command("import")
def import_cmd(content_dir: DirArg = None, local: LocalOpt = None) -> None:
    """Validate and import the content packs into the database."""
    packs = _load(content_dir, local)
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
    typer.echo(f"Audio: {report.generated} generated, {report.downloaded} downloaded, "
               f"{report.skipped} already present.")
    if report.failed:
        typer.echo(f"{len(report.failed)} recording(s) could not be downloaded; those sentences "
                   "have no audio until the next 'tcf audio build':", err=True)
        for url in report.failed:
            typer.echo(f"  {url}", err=True)


def _latest(name: str, pattern: str) -> Path:
    """Newest downloaded file of a source: data/sources/<name>/<date>/<pattern>."""
    found = sorted((get_settings().sources_dir / name).glob(f"*/{pattern}"))
    if not found:
        typer.echo(f"No {pattern} under data/sources/{name}: run 'tcf sources fetch {name}'.",
                   err=True)
        raise typer.Exit(1)
    return found[-1]


def _lexicon() -> "Lexicon":
    from tcf.sources.lexicon import Lexicon

    path = get_settings().lexicon_path
    if not path.is_file():
        typer.echo("No data/lexicon.tsv: run 'tcf lexicon build' first.", err=True)
        raise typer.Exit(1)
    return Lexicon.load(path)


@lexicon_app.command("build")
def lexicon_build() -> None:
    """Build data/lexicon.tsv from the downloaded Lexique and FLELex files."""
    from tcf.sources.lexicon import build_lexicon

    out = get_settings().lexicon_path
    rows = build_lexicon(_latest("lexique", "Lexique*.zip"),
                         _latest("flelex", "FleLex_CRF.csv"), out)
    typer.echo(f"Lexicon: {rows} forms written to {out}.")


@tag_app.command("text")
def tag_text(text: str, coverage: float = 0.95) -> None:
    """Estimate the CEFR level of one text."""
    from tcf.sources.tagger import text_level

    result = text_level(text, _lexicon(), coverage)
    shares = ", ".join(f"{k} {v:.0%}" for k, v in result.coverage_by_level.items())
    typer.echo(f"Level: {result.level}\nCoverage: {shares}")
    typer.echo(f"Grammar: {', '.join(result.grammar_flags) or '-'}")
    typer.echo(f"Unknown: {', '.join(result.unknown) or '-'}")


@tag_app.command("calibrate")
def tag_calibrate(content_dir: DirArg = None, local: LocalOpt = None,
                  coverage: float = 0.95) -> None:
    """Compare estimated levels with the levels written in the packs."""
    from tcf.sources.tagger import calibrate

    result = calibrate(_load(content_dir, local), _lexicon(), coverage)
    if not result.n:
        typer.echo("No listening, reading or dictation items found.")
        return
    typer.echo(f"Items: {result.n}  exact: {result.exact / result.n:.0%}  "
               f"within one level: {result.adjacent / result.n:.0%}")


@sources_app.command("fetch")
def sources_fetch(name: str) -> None:
    """Download a source (tatoeba, lexique, flelex, service-public) into data/sources."""
    from datetime import date

    from tcf.sources.fetch import SOURCES, fetch

    if name not in SOURCES:
        typer.echo(f"Unknown source {name!r}; choose from {', '.join(SOURCES)}.", err=True)
        raise typer.Exit(1)
    files = fetch(name, get_settings().sources_dir, date.today())
    typer.echo(f"{name}: {len(files)} file(s) downloaded; see data/sources/manifest.json.")


@app.command()
def candidates(
    source: Annotated[str, typer.Argument(help="tatoeba or service-public")],
    level: Annotated[str, typer.Option(help="Estimated CEFR level to keep")] = "B1",
    theme: Annotated[str | None, typer.Option(help="One of the app's 15 themes")] = None,
    limit: int = 40,
    out: Annotated[Path | None, typer.Option(help="Write YAML here instead of stdout")] = None,
) -> None:
    """List sentences or excerpts at a level and theme, for writing new content."""
    from dataclasses import asdict

    import yaml

    from tcf.sources.candidates import service_public_excerpts, tatoeba_candidates

    lex = _lexicon()
    if source == "tatoeba":
        folder = _latest("tatoeba", "fra_sentences_detailed.tsv.bz2").parent
        found: list[object] = list(tatoeba_candidates(folder, lex, level, theme, limit))
    elif source == "service-public":
        found = list(service_public_excerpts(_latest("service-public", "vosdroits-latest.zip"),
                                             lex, level, theme, limit))
    else:
        typer.echo("Source must be 'tatoeba' or 'service-public'.", err=True)
        raise typer.Exit(1)
    rows = [asdict(c) for c in found]  # type: ignore[call-overload]
    text = yaml.safe_dump(rows, allow_unicode=True, sort_keys=False, width=100)
    if out:
        out.write_text(text, encoding="utf-8", newline="\n")
        typer.echo(f"{len(found)} candidate(s) written to {out}.")
    else:
        typer.echo(text)


def _session() -> "Session":
    return session_factory()()


@items_app.command("report")
def items_report(
    min_attempts: Annotated[int, typer.Option(help="Only questions answered this often")] = 1,
) -> None:
    """List questions whose answers look suspicious (a distractor beats the key, or the
    question is always/never answered right), then the rest."""
    from tcf.exam.service import item_report

    session = _session()
    try:
        stats = [s for s in item_report(session) if s.attempts >= min_attempts]
    finally:
        session.close()
    if not stats:
        typer.echo("No answers yet.")
        return
    typer.echo(f"{'question':<28} {'n':>4} {'right':>6} {'top wrong':>10}  flag")
    for s in stats:
        wrong = "-"
        if s.top_distractor is not None:
            wrong = f"{'ABCD'[s.top_distractor]} {s.top_distractor_share:.0%}"
        typer.echo(f"{s.question_id:<28} {s.attempts:>4} {s.p_correct:>6.0%} {wrong:>10}  "
                   f"{s.flag or ''}")
