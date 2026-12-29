"""The single-container deployment serves the web app itself, without nginx in front."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from tcf.config import Settings
from tcf.main import create_app

SCRIPT = "console.log('tcf');\n" * 500
WAV = b"RIFF" + bytes(range(256)) * 40


@pytest.fixture()
def web(tmp_path: Path) -> TestClient:
    (tmp_path / "web" / "assets").mkdir(parents=True)
    (tmp_path / "web" / "index.html").write_text("<!doctype html><title>TCF</title>", "utf-8")
    (tmp_path / "web" / "assets" / "index-abc123.js").write_bytes(SCRIPT.encode())
    (tmp_path / "audio").mkdir()
    (tmp_path / "audio" / "clip.wav").write_bytes(WAV)
    return TestClient(create_app(
        Settings(static_dir=tmp_path / "web", audio_dir=tmp_path / "audio", data_dir=tmp_path)))


def test_scripts_are_compressed_and_cached(web: TestClient) -> None:
    response = web.get("/assets/index-abc123.js", headers={"Accept-Encoding": "gzip"})
    assert response.headers["content-encoding"] == "gzip"
    assert int(response.headers["content-length"]) < len(SCRIPT) / 4
    assert response.text == SCRIPT
    assert "immutable" in response.headers["cache-control"]


def test_the_page_itself_is_always_revalidated(web: TestClient) -> None:
    assert web.get("/").headers["cache-control"] == "no-cache"


def test_audio_is_never_compressed_so_seeking_works(web: TestClient) -> None:
    whole = web.get("/audio/clip.wav", headers={"Accept-Encoding": "gzip"})
    assert "content-encoding" not in whole.headers
    part = web.get("/audio/clip.wav",
                   headers={"Accept-Encoding": "gzip", "Range": "bytes=1000-1999"})
    assert part.status_code == 206
    assert "content-encoding" not in part.headers
    assert part.content == WAV[1000:2000]
