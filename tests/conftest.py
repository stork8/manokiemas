import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from appwatch.catalogue import load_catalogue  # noqa: E402
from appwatch.snapshot import load_snapshot  # noqa: E402

FIX = ROOT / "fixtures"
WEEK = FIX / "clinic-week" / "snapshots"
QUIET = FIX / "clinic-quiet" / "snapshots"


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Fail any test that tries to open a network connection."""
    import socket

    def guard(*a, **k):
        raise RuntimeError("Network access is not allowed in tests")
    monkeypatch.setattr(socket.socket, "connect", guard)
    monkeypatch.setattr(socket, "create_connection", guard)


@pytest.fixture(scope="session")
def catalogue():
    return load_catalogue()


@pytest.fixture(scope="session")
def baseline():
    return load_snapshot(WEEK / "2026-11-28T09-00")


@pytest.fixture(scope="session")
def later():
    return load_snapshot(WEEK / "2026-12-03T09-05")


@pytest.fixture(scope="session")
def quiet_pair():
    return load_snapshot(QUIET / "2026-12-04T09-00"), load_snapshot(QUIET / "2026-12-05T09-00")


@pytest.fixture
def snapshot_copy(tmp_path):
    """Copy a fixture snapshot so a test can edit it."""
    def make(src: Path, name: str, captured_at: str | None = None) -> Path:
        dst = tmp_path / name
        shutil.copytree(src, dst)
        if captured_at:
            meta = json.loads((dst / "meta.json").read_text(encoding="utf-8"))
            meta["capturedAt"] = captured_at
            (dst / "meta.json").write_text(json.dumps(meta), encoding="utf-8")
        return dst
    return make


def edit_json(path: Path, fn):
    data = json.loads(path.read_text(encoding="utf-8"))
    fn(data)
    path.write_text(json.dumps(data), encoding="utf-8")
