"""Tests for cloud deploy readiness: URL normalization, Basic Auth, and multi-user spaces."""

import base64
import os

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
