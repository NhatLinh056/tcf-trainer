"""Pack compressed audio (.wav -> 48kbps mono .mp3) + lexicon.tsv into data/tcf-media.tar.gz.

Uses local ``ffmpeg`` if installed; otherwise runs a disposable Docker image
(``mwader/static-ffmpeg:7.1``) so no manual installation is required on Windows.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import tarfile
import tempfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
AUDIO_DIR = DATA_DIR / "audio"
LEXICON = DATA_DIR / "lexicon.tsv"
OUT_ARCHIVE = DATA_DIR / "tcf-media.tar.gz"
FFMPEG_IMAGE = "mwader/static-ffmpeg:7.1"


def _convert_wav_local(src: Path, dst: Path) -> None:
    subprocess.run(
        [
            "ffmpeg", "-y", "-loglevel", "error",
            "-i", str(src),
            "-ac", "1", "-ar", "24000", "-b:a", "48k",
            str(dst),
        ],
        check=True,
    )


def _convert_all_with_docker(wav_files: list[Path], out_audio: Path) -> None:
    print(f"Using Docker image {FFMPEG_IMAGE} to convert {len(wav_files)} .wav files ...")
    # mwader/static-ffmpeg is scratch (no shell), so layer /ffmpeg onto python:3.12-slim once.
    helper_tag = "tcf-ffmpeg-runner:local"
    subprocess.run(
        ["docker", "build", "-t", helper_tag, "-"],
        input=f"FROM {FFMPEG_IMAGE} AS ff\nFROM python:3.12-slim\nCOPY --from=ff /ffmpeg /usr/local/bin/ffmpeg\n",
        text=True,
        check=True,
    )
    py_script = (
        "import pathlib, subprocess; "
        "from concurrent.futures import ThreadPoolExecutor, as_completed; "
        "files = sorted(pathlib.Path('/in').glob('*.wav')); "
        "conv = lambda p: subprocess.run(['ffmpeg','-y','-loglevel','error','-i',str(p),"
        "'-ac','1','-ar','24000','-b:a','48k',f'/out/{p.stem}.mp3'], check=True); "
        "pool = ThreadPoolExecutor(max_workers=8); "
        "futs = [pool.submit(conv, f) for f in files]; "
        "[print(f'  Converted {i}/{len(files)}', flush=True) for i, fut in enumerate(as_completed(futs), 1) "
        "if (fut.result() is None) and (i % 250 == 0 or i == len(files))]; "
        "pool.shutdown()"
    )
    subprocess.run(
        [
            "docker", "run", "--rm",
            "-v", f"{AUDIO_DIR}:/in:ro",
            "-v", f"{out_audio}:/out",
            helper_tag,
            "python", "-c", py_script,
        ],
        check=True,
    )


def main() -> int:
    if not AUDIO_DIR.is_dir():
        print(f"Missing audio directory: {AUDIO_DIR}", file=sys.stderr)
        return 1

    wav_files = sorted(AUDIO_DIR.glob("*.wav"))
    mp3_files = sorted(AUDIO_DIR.glob("*.mp3"))
    print(f"Found {len(wav_files)} .wav and {len(mp3_files)} .mp3 files in {AUDIO_DIR}")

    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp)
        stage_audio = stage / "audio"
        stage_audio.mkdir(parents=True, exist_ok=True)

        # Copy existing real-person MP3s directly (skip if a wav has the same stem? Prefer real mp3).
        for mp3 in mp3_files:
            shutil.copy2(mp3, stage_audio / mp3.name)

        if wav_files:
            if shutil.which("ffmpeg"):
                print(f"Using local ffmpeg to convert {len(wav_files)} .wav files ...")
                with ThreadPoolExecutor(max_workers=8) as pool:
                    futures = [
                        pool.submit(_convert_wav_local, src, stage_audio / f"{src.stem}.mp3")
                        for src in wav_files
                    ]
                    for done, fut in enumerate(as_completed(futures), start=1):
                        fut.result()
                        if done % 250 == 0 or done == len(wav_files):
                            print(f"  Converted {done}/{len(wav_files)}")
            else:
                _convert_all_with_docker(wav_files, stage_audio)

        if LEXICON.is_file():
            shutil.copy2(LEXICON, stage / "lexicon.tsv")
            print(f"Included lexicon.tsv ({LEXICON.stat().st_size / 1_048_576:.1f} MB raw)")

        print(f"Creating archive {OUT_ARCHIVE} ...")
        with tarfile.open(OUT_ARCHIVE, "w:gz", compresslevel=6) as tf:
            tf.add(stage_audio, arcname="audio")
            if (stage / "lexicon.tsv").is_file():
                tf.add(stage / "lexicon.tsv", arcname="lexicon.tsv")

    size_mb = OUT_ARCHIVE.stat().st_size / 1_048_576
    total_mp3 = len({p.stem for p in wav_files} | {p.stem for p in mp3_files})
    print(f"Done! {OUT_ARCHIVE} = {size_mb:.1f} MB ({total_mp3} unique audio keys)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
