"""Tests for cloud deploy readiness: URL normalization, Basic Auth, and multi-user spaces."""

import base64
import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text

from tcf.config import Settings, normalize_database_url
from tcf.content.models import GrammarNote
from tcf.db import Base
from tcf.main import create_app
from tcf.spaces import SPACE_COOKIE, clear_space_cache

TEST_DATABASE_URL = os.environ.get(
    "TCF_TEST_DATABASE_URL", "postgresql+psycopg://tcf:tcf@localhost:5433/tcf_test"
)


def test_normalize_database_url() -> None:
    assert (
        normalize_database_url("postgres://u:p@host/db?sslmode=require")
        == "postgresql+psycopg://u:p@host/db?sslmode=require"
    )
    assert (
        normalize_database_url("postgresql://u:p@host/db")
        == "postgresql+psycopg://u:p@host/db"
    )
    assert (
        normalize_database_url("postgresql+psycopg://u:p@host/db")
        == "postgresql+psycopg://u:p@host/db"
    )


def test_optional_basic_auth_protects_api_but_allows_health() -> None:
    app = create_app(Settings(app_password="secret-pw", database_url=TEST_DATABASE_URL))
    with TestClient(app) as client:
        assert client.get("/api/health").status_code == 200
        assert client.get("/api/spaces/current").status_code == 401

        bad = base64.b64encode(b"user:wrong").decode()
        assert (
            client.get(
                "/api/spaces/current", headers={"Authorization": f"Basic {bad}"}
            ).status_code
            == 401
        )
        ok = base64.b64encode(b"user:secret-pw").decode()
        res = client.get(
            "/api/spaces/current", headers={"Authorization": f"Basic {ok}"}
        )
        assert res.status_code == 200
        assert res.json() == {"multi_user": False, "space_id": None}


def test_multi_user_schemas_isolate_learners_and_support_switching() -> None:
    clear_space_cache()
    eng = create_engine(TEST_DATABASE_URL)
    import tcf.models  # noqa: F401

    Base.metadata.create_all(eng)
    created_schemas: list[str] = []
    # Ensure one canonical grammar note exists in public for schema copy verification.
    from sqlalchemy.orm import Session

    with Session(bind=eng) as sess:
        if sess.get(GrammarNote, "gn-multi-test") is None:
            sess.add(GrammarNote(
                id="gn-multi-test",
                level="B1",
                title="Shared note",
                body_md="Shared content",
                category="grammar",
                order=1,
                examples=[],
            ))
            sess.commit()

    app = create_app(
        Settings(database_url=TEST_DATABASE_URL, multi_user=True, max_spaces=50)
    )
    try:
        with TestClient(app) as alice, TestClient(app) as bob:
            r_alice = alice.get("/api/spaces/current")
            assert r_alice.status_code == 200
            alice_id = r_alice.json()["space_id"]
            assert alice_id.startswith("u_")
            assert alice.cookies.get(SPACE_COOKIE) == alice_id
            created_schemas.append(alice_id)

            r_bob = bob.get("/api/spaces/current")
            assert r_bob.status_code == 200
            bob_id = r_bob.json()["space_id"]
            assert bob_id != alice_id
            created_schemas.append(bob_id)

            # Both learners receive canonical content.
            assert any(n["id"] == "gn-multi-test" for n in alice.get("/api/grammar-notes").json())
            assert any(n["id"] == "gn-multi-test" for n in bob.get("/api/grammar-notes").json())

            # Alice updates her target level to C1; Bob stays at default B1.
            put = alice.put(
                "/api/profile",
                json={
                    "target_level": "C1",
                    "exam_date": None,
                    "daily_minutes": 90,
                    "ignore_punct": True,
                    "ignore_accents": False,
                },
            )
            assert put.status_code == 200
            assert alice.get("/api/profile").json()["target_level"] == "C1"
            assert bob.get("/api/profile").json()["target_level"] == "B1"

            # Switching Bob's browser to Alice's code loads Alice's C1 profile.
            bad_switch = bob.post("/api/spaces/switch", json={"space_id": "u_0000000000"})
            assert bad_switch.status_code == 404
            sw = bob.post("/api/spaces/switch", json={"space_id": alice_id})
            assert sw.status_code == 200
            assert bob.get("/api/profile").json()["target_level"] == "C1"
    finally:
        with eng.begin() as conn:
            for schema in created_schemas:
                conn.exec_driver_sql(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')
            conn.execute(text("DELETE FROM public.grammar_notes WHERE id = 'gn-multi-test'"))
        clear_space_cache()
        eng.dispose()


def test_link_existing_audio_and_sync_to_existing_spaces(tmp_path: object) -> None:
    from sqlalchemy.orm import Session

    from tcf.audio.builder import VOCAB_VOICE, audio_key, link_existing_audio, script_key
    from tcf.content.models import Dictation, Question, VocabEntry
    from tcf.spaces import ensure_space, sync_audio_keys_to_all_spaces

    assert isinstance(tmp_path, Path)
    clear_space_cache()
    eng = create_engine(TEST_DATABASE_URL)
    import tcf.models  # noqa: F401

    Base.metadata.create_all(eng)
    space_name = "u_audiotest1"
    script = [{"voice": "f1", "text": "Bonjour tout le monde."}]
    q_key = script_key(script)
    d_key = audio_key("f1", "Il pleut.")
    v_key = audio_key(VOCAB_VOICE, "bonjour-test-audio")
    ex_key = audio_key(VOCAB_VOICE, "Salut test.")
    audio_dir = tmp_path / "audio"
    audio_dir.mkdir(parents=True)
    for k in (q_key, d_key, v_key, ex_key):
        (audio_dir / f"{k}.mp3").write_bytes(b"mp3")

    try:
        with Session(bind=eng) as sess:
            sess.add(GrammarNote(
                id="gn-audio-test", level="A2", title="T", body_md="B",
                category="grammar", order=1,
                examples=[{"fr": "Salut test.", "vi": "Chào"}],
            ))
            sess.add(Question(
                id="q-audio-test", section="listening", level="A2", topic="t",
                prompt="P?", options=["a", "b"], answer=0, explanation_vi="E",
                script=script, difficulty=250.0,
            ))
            sess.add(Dictation(
                id="di-audio-test", level="A2", topic="t", title="D",
                voice="f1", sentences=["Il pleut."], audio_keys=[None],
            ))
            sess.add(VocabEntry(
                id="vo-audio-test", fr="bonjour-test-audio", vi="chào",
                level="A2", theme="t", source="content",
            ))
            sess.commit()

        # Create learner space BEFORE audio keys exist in public.
        ensure_space(eng, space_name, allow_create=True, max_spaces=50)

        with Session(bind=eng) as sess:
            updated = link_existing_audio(sess, audio_dir)
            sess.commit()
            assert updated == 4
            assert sess.get(Question, "q-audio-test").audio_key == q_key  # type: ignore[union-attr]
            assert sess.get(Dictation, "di-audio-test").audio_keys == [d_key]  # type: ignore[union-attr]
            assert sess.get(VocabEntry, "vo-audio-test").audio_key == v_key  # type: ignore[union-attr]
            assert sess.get(GrammarNote, "gn-audio-test").examples[0]["audio_key"] == ex_key  # type: ignore[union-attr]

        synced = sync_audio_keys_to_all_spaces(eng)
        assert synced >= 1
        with eng.connect() as conn:
            got_q = conn.execute(
                text(f'SELECT audio_key FROM "{space_name}".questions WHERE id = :id'),
                {"id": "q-audio-test"},
            ).scalar()
            got_d = conn.execute(
                text(f'SELECT audio_keys FROM "{space_name}".dictations WHERE id = :id'),
                {"id": "di-audio-test"},
            ).scalar()
            got_v = conn.execute(
                text(f'SELECT audio_key FROM "{space_name}".vocab_entries WHERE id = :id'),
                {"id": "vo-audio-test"},
            ).scalar()
            assert got_q == q_key
            assert got_d == [d_key]
            assert got_v == v_key
    finally:
        with eng.begin() as conn:
            conn.exec_driver_sql(f'DROP SCHEMA IF EXISTS "{space_name}" CASCADE')
            for tbl, col, val in (
                ("questions", "id", "q-audio-test"),
                ("dictations", "id", "di-audio-test"),
                ("vocab_entries", "id", "vo-audio-test"),
                ("grammar_notes", "id", "gn-audio-test"),
            ):
                conn.execute(text(f"DELETE FROM public.{tbl} WHERE {col} = :v"), {"v": val})
        clear_space_cache()
        eng.dispose()


def test_changed_content_is_imported_once_and_reaches_existing_spaces(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A redeployment with new packs updates the database; a plain restart does not."""
    from sqlalchemy.orm import Session

    import tcf.models  # noqa: F401
    from tcf import deploy_boot
    from tcf.content.importer import ImportReport, Pack
    from tcf.content.models import Question
    from tcf.spaces import ensure_space

    clear_space_cache()
    eng = create_engine(TEST_DATABASE_URL)
    Base.metadata.create_all(eng)
    space = "u_deploytest1"
    content = tmp_path / "content"
    (content / "listening").mkdir(parents=True)
    pack = content / "listening" / "a.yaml"
    pack.write_text("v1")
    settings = Settings(database_url=TEST_DATABASE_URL, content_dir=content)
    monkeypatch.delenv("TCF_AUTO_IMPORT", raising=False)
    monkeypatch.setattr(deploy_boot, "get_settings", lambda: settings)
    monkeypatch.setattr(deploy_boot, "load_packs", lambda *_: [])
    imports: list[str] = []

    def fake_import(session: Session, _packs: list[Pack]) -> ImportReport:
        qid = f"q-deploy-{len(imports)}"
        imports.append(qid)
        session.add(Question(
            id=qid, section="structures", level="A2", topic="t", prompt=qid,
            options=["a", "b"], answer=0, explanation_vi="E", difficulty=250.0,
        ))
        return ImportReport(created=1)

    monkeypatch.setattr(deploy_boot, "import_packs", fake_import)
    try:
        deploy_boot._seed_content_if_needed()
        ensure_space(eng, space, allow_create=True)
        deploy_boot._seed_content_if_needed()
        assert imports == ["q-deploy-0"]

        pack.write_text("v2")
        deploy_boot._seed_content_if_needed()
        assert imports == ["q-deploy-0", "q-deploy-1"]

        clear_space_cache()  # the restarted server checks each space on its first request
        ensure_space(eng, space, allow_create=False)
        with eng.connect() as conn:
            assert conn.execute(text(
                f"SELECT count(*) FROM \"{space}\".questions WHERE id LIKE 'q-deploy-%'"
            )).scalar() == 2
    finally:
        with eng.begin() as conn:
            conn.exec_driver_sql(f'DROP SCHEMA IF EXISTS "{space}" CASCADE')
            conn.execute(text("DELETE FROM public.questions WHERE id LIKE 'q-deploy-%'"))
            conn.execute(text("DROP TABLE IF EXISTS public.deploy_state"))
        clear_space_cache()
        eng.dispose()
