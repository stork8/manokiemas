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
    """Fail any test that tries to open a network connection (loopback is allowed,
    for the local web UI tests)."""
    import socket
    real_connect = socket.socket.connect
    real_create = socket.create_connection

    def _local(addr):
        return isinstance(addr, tuple) and addr[0] in ("127.0.0.1", "localhost")

    def guard_connect(self, addr, *a, **k):
        if _local(addr):
            return real_connect(self, addr, *a, **k)
        raise RuntimeError("Network access is not allowed in tests")

    def guard_create(addr, *a, **k):
        if _local(addr):
            return real_create(addr, *a, **k)
        raise RuntimeError("Network access is not allowed in tests")
    monkeypatch.setattr(socket.socket, "connect", guard_connect)
    monkeypatch.setattr(socket, "create_connection", guard_create)


WATCHDOG = FIX / "watchdog"


@pytest.fixture
def make_demo(tmp_path):
    """make_demo("ms-clinic") -> work folder played up to the scenario's demo day."""
    from appwatch.server import prepare_demo

    def _make(scenario="ms-clinic", name=None):
        wd = tmp_path / (name or scenario)
        prepare_demo(wd, scenario)
        return wd
    return _make


@pytest.fixture
def fresh_workdir(tmp_path):
    """fresh_workdir("ms-clinic") -> initialised work folder, no check run yet."""
    from appwatch.tenant import init_workdir

    def _make(scenario="ms-clinic"):
        return init_workdir(WATCHDOG / scenario, tmp_path / ("fresh-" + scenario))
    return _make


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
