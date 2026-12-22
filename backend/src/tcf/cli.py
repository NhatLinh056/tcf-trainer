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
        typer.echo(f"{len(report.failed)} recording(s) could not be downloaded; they stay "
                   "missing until the next 'tcf audio build':", err=True)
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


@app.command("gaps")
def gaps_cmd(
    content_dir: DirArg = None,
    local: LocalOpt = None,
    show_all: Annotated[bool, typer.Option("--all", help="Show every unit/kind count")] = False,
) -> None:
    """Report thin learning-path units and vocab human-audio coverage."""
    from tcf.sources.gaps import analyze_content_gaps
    from tcf.sources.lexicon import LEVELS

    report = analyze_content_gaps(_load(content_dir, local))
    rows = report.unit_counts if show_all else report.unit_gaps
    if rows:
        typer.echo(f"{'unit':<18} {'lvl':<4} {'theme':<16} {'kind':<10} {'cur/tgt':>8}")
        for g in rows:
            typer.echo(
                f"{g.unit_id:<18} {g.level:<4} {g.theme:<16} {g.kind:<10} "
                f"{g.current:>3}/{g.target:<4}"
            )
    else:
        typer.echo("All units meet minimum targets.")
    with_audio = report.vocab_total - report.vocab_missing_human_audio
    typer.echo(
        f"\nVocab human audio: {with_audio}/{report.vocab_total} words have Lingua Libre audio "
        f"({report.vocab_missing_human_audio} missing)."
    )
    typer.echo("\nLevel totals (practice + vocab):")
    for kind, by_level in report.level_totals.items():
        if not by_level:
            continue
        summary = ", ".join(f"{lvl}={by_level[lvl]}" for lvl in LEVELS if lvl in by_level)
        typer.echo(f"  {kind:<12} {summary}")


@sources_app.command("fetch")
def sources_fetch(
    name: str,
    limit: Annotated[int, typer.Option(help="Article limit for wikinews")] = 60,
    category: Annotated[
        str, typer.Option(help="MediaWiki category for wikinews")
    ] = "Catégorie:Article publié",
) -> None:
    """Download a source (tatoeba, lexique, flelex, service-public, wikinews)."""
    from datetime import date

    from tcf.sources.fetch import SOURCES, fetch

    if name == "wikinews":
        from tcf.sources.wikinews import fetch_wikinews

        out = fetch_wikinews(get_settings().sources_dir, date.today(),
                             limit=limit, category=category)
        typer.echo(f"wikinews: saved to {out}; see data/sources/manifest.json.")
        return
    if name not in SOURCES:
        choices = ", ".join([*SOURCES, "wikinews"])
        typer.echo(f"Unknown source {name!r}; choose from {choices}.", err=True)
        raise typer.Exit(1)
    files = fetch(name, get_settings().sources_dir, date.today())
    typer.echo(f"{name}: {len(files)} file(s) downloaded; see data/sources/manifest.json.")


@sources_app.command("match-lingualibre")
def sources_match_lingualibre(
    file: Annotated[Path | None, typer.Option(help="Limit to one vocab YAML file")] = None,
    limit: Annotated[int, typer.Option(help="Max words to query")] = 30,
    write: Annotated[bool, typer.Option(help="Patch matching YAML files in-place")] = False,
    delay: Annotated[float, typer.Option(help="Seconds between API requests")] = 0.5,
) -> None:
    """Find permitted Lingua Libre recordings for vocab words missing ``audio:``."""
    import time

    from tcf.content.schemas import AudioRef, VocabItem
    from tcf.sources.lingualibre import find_lingualibre_audio, patch_vocab_yaml_audio

    settings = get_settings()
    local_prefix = f"{settings.local_content_dir.name}/"

    def fs_path(pack: Pack) -> Path:
        if pack.path.startswith(local_prefix):
            return settings.local_content_dir / pack.path.removeprefix(local_prefix)
        return settings.content_dir / pack.path

    packs = [p for p in _load(None, None) if p.kind == "vocab"]
    if file is not None:
        target = file.resolve()
        packs = [p for p in packs if fs_path(p).resolve() == target]
        if not packs:
            typer.echo(f"Vocab pack not found: {file}", err=True)
            raise typer.Exit(1)

    matched: dict[Path, dict[str, AudioRef]] = {}
    checked = found = 0
    try:
        for pack in packs:
            pack_file = fs_path(pack)
            for item in pack.items:
                if not isinstance(item, VocabItem) or item.audio is not None:
                    continue
                if checked >= limit:
                    break
                if checked and delay:
                    time.sleep(delay)
                checked += 1
                try:
                    ref = find_lingualibre_audio(item.fr)
                except OSError as exc:
                    typer.echo(f"  ! stopped on {item.id} ({item.fr}): {exc}", err=True)
                    checked = limit
                    break
                if ref is not None:
                    matched.setdefault(pack_file, {})[item.id] = ref
                    found += 1
                    typer.echo(f"  + {item.id} ({item.fr}) -> {ref.author} [{ref.licence}]")
                else:
                    typer.echo(f"  - {item.id} ({item.fr}) -> no permitted match")
            if checked >= limit:
                break
    finally:
        typer.echo(f"Checked {checked} word(s): {found} match(es) found.")
        if write and matched:
            total_patched = 0
            for path, entries in matched.items():
                total_patched += patch_vocab_yaml_audio(path, entries)
            typer.echo(f"Patched {total_patched} vocab item(s).")
        elif found and not write:
            typer.echo(f"Dry run only (re-run with --write to patch under {settings.content_dir}).")


@sources_app.command("import-common-voice")
def sources_import_common_voice(
    source_path: Annotated[Path, typer.Argument(help="Extracted Common Voice dir or .tar.gz")],
    level: Annotated[str, typer.Option(help="Estimated CEFR level")] = "B1",
    theme: Annotated[str | None, typer.Option(help="One of the app's 15 themes")] = None,
    accent: Annotated[str | None, typer.Option(help="Filter by accent substring")] = None,
    dictations: Annotated[int, typer.Option(help="Max dictation items to build")] = 5,
    sentences: Annotated[int, typer.Option(help="Sentences per dictation (4-8)")] = 5,
    out: Annotated[Path | None, typer.Option(help="Output YAML path (content-local)")] = None,
) -> None:
    """Copy local Common Voice MP3 clips into data/audio and build a dictation pack."""
    from datetime import date

    from tcf.sources.common_voice import build_common_voice_pack

    settings = get_settings()
    dest = out or (
        settings.local_content_dir / "dictation" / f"common-voice-{level.lower()}.yaml"
    )
    count = build_common_voice_pack(
        source_path,
        _lexicon(),
        settings.audio_dir,
        dest,
        level=level,
        theme=theme,
        accent=accent,
        dictations=dictations,
        sentences_per_dictation=sentences,
        day=date.today(),
    )
    typer.echo(f"Common Voice: {count} dictation(s) written to {dest}.")


def _fetch_candidates_for_pair(
    source: str,
    lex: "Lexicon",
    level: str,
    theme: str | None,
    limit: int,
    *,
    public_only: bool,
    has_vi: bool,
    accent: str | None,
    path: Path | None,
) -> list[object]:
    if source == "tatoeba":
        from tcf.sources.candidates import tatoeba_candidates

        folder = path or _latest("tatoeba", "fra_sentences_detailed.tsv.bz2").parent
        return list(tatoeba_candidates(
            folder, lex, level, theme, limit, public_only=public_only, has_vi=has_vi
        ))
    if source == "service-public":
        from tcf.sources.candidates import service_public_excerpts

        archive = path or _latest("service-public", "vosdroits-latest.zip")
        return list(service_public_excerpts(archive, lex, level, theme, limit))
    if source == "wikinews":
        from tcf.sources.wikinews import wikinews_excerpts

        dump = path or _latest("wikinews", "articles.json")
        return list(wikinews_excerpts(dump, lex, level, theme, limit))
    if source == "common-voice":
        from tcf.sources.common_voice import common_voice_candidates

        if path is None:
            typer.echo("--path is required for common-voice.", err=True)
            raise typer.Exit(1)
        return list(common_voice_candidates(path, lex, level, theme, limit, accent=accent))
    typer.echo(
        "Source must be 'tatoeba', 'service-public', 'wikinews', or 'common-voice'.",
        err=True,
    )
    raise typer.Exit(1)


@app.command()
def candidates(
    source: Annotated[
        str, typer.Argument(help="tatoeba, service-public, wikinews, or common-voice")
    ],
    level: Annotated[str, typer.Option(help="Estimated CEFR level to keep")] = "B1",
    theme: Annotated[str | None, typer.Option(help="One of the app's 15 themes")] = None,
    limit: int = 40,
    for_gaps: Annotated[
        bool, typer.Option("--for-gaps", help="Target thinnest unit (level, theme) pairs")
    ] = False,
    public_only: Annotated[
        bool, typer.Option("--public-only", help="Tatoeba: keep only public-repo licences")
    ] = False,
    has_vi: Annotated[
        bool, typer.Option("--has-vi", help="Tatoeba: require a Vietnamese translation")
    ] = False,
    accent: Annotated[
        str | None, typer.Option(help="Common Voice: filter by accent substring")
    ] = None,
    path: Annotated[
        Path | None, typer.Option(help="Override dump directory or archive path")
    ] = None,
    out: Annotated[Path | None, typer.Option(help="Write YAML here instead of stdout")] = None,
) -> None:
    """List sentences or excerpts at a level and theme, for writing new content."""
    from dataclasses import asdict

    import yaml

    from tcf.sources.gaps import analyze_content_gaps, gap_targets_for_source

    lex = _lexicon()
    if for_gaps:
        pairs = gap_targets_for_source(analyze_content_gaps(_load(None, None)), source)
        per_pair = max(1, (limit + len(pairs) - 1) // len(pairs)) if pairs else limit
        found: list[object] = []
        for target_level, target_theme in pairs:
            batch = _fetch_candidates_for_pair(
                source, lex, target_level, target_theme, per_pair,
                public_only=public_only, has_vi=has_vi, accent=accent, path=path,
            )
            found.extend(batch)
            if len(found) >= limit:
                found = found[:limit]
                break
    else:
        found = _fetch_candidates_for_pair(
            source, lex, level, theme, limit,
            public_only=public_only, has_vi=has_vi, accent=accent, path=path,
        )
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


@items_app.command("flags")
def items_flags() -> None:
    """List questions currently flagged by the learner, with their latest report."""
    from sqlalchemy import select

    from tcf.content.models import Question, QuestionFlag

    session = _session()
    try:
        questions = list(session.scalars(
            select(Question).where(Question.flagged.is_(True)).order_by(Question.id)
        ))
        latest: dict[str, QuestionFlag] = {}
        if questions:
            for flag in session.scalars(
                select(QuestionFlag)
                .where(QuestionFlag.question_id.in_([q.id for q in questions]))
                .order_by(QuestionFlag.id)
            ):
                latest[flag.question_id] = flag
    finally:
        session.close()
    if not questions:
        typer.echo("No flagged questions.")
        return
    for q in questions:
        report_flag = latest.get(q.id)
        detail = (
            f"{report_flag.day.isoformat()}: {report_flag.reason}"
            if report_flag
            else "(no report row)"
        )
        typer.echo(f"{q.id:<28} {detail}")


@items_app.command("unflag")
def items_unflag(question_id: str) -> None:
    """Clear the flagged state so a fixed question returns to practice."""
    from tcf.content.models import Question

    session = _session()
    try:
        question = session.get(Question, question_id)
        if question is None:
            typer.echo(f"Question not found: {question_id}", err=True)
            raise typer.Exit(1)
        question.flagged = False
        session.commit()
    finally:
        session.close()
    typer.echo(f"Unflagged: {question_id}")
