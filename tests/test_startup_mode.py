"""Tes untuk backend/scripts/startup_mode.py: banner .bat harus mencerminkan perilaku server yang sebenarnya."""
from __future__ import annotations

import importlib.util
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

_spec = importlib.util.spec_from_file_location("startup_mode", ROOT / "backend" / "scripts" / "startup_mode.py")
sm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(sm)


def _text(*args) -> str:
    return "\n".join(sm.describe(*args))


def test_start_paused_true_always_paused():
    out = _text("demo", True, False, True, False)  # status tersimpan "aktif" diabaikan, seperti orchestrator.init
    assert "mulai PAUSED (START_PAUSED=true)" in out
    assert "AKTIF" not in out


def test_start_paused_false_follows_saved_pause():
    out = _text("demo", True, False, False, True)
    assert "mulai PAUSED" in out and "Pause terakhir" in out


def test_start_paused_false_and_not_paused_is_active_with_auto_orders():
    out = _text("demo", True, False, False, False)
    assert "Server mulai AKTIF" in out and "OTOMATIS" in out and "DEMO" in out
    assert "PAUSED (START_PAUSED=true)" not in out  # banner lama yang menyesatkan


def test_no_saved_state_counts_as_active():
    assert "Server mulai AKTIF" in _text("demo", True, False, False, None)


def test_auto_execute_off_says_no_orders():
    out = _text("demo", False, False, False, False)
    assert "AUTO_EXECUTE=false" in out and "TIDAK mengirim order" in out


def test_paper_mode_is_simulation():
    out = _text("paper", False, False, False, False)
    assert "PAPER" in out and "tanpa order ke broker" in out


def test_live_mode_warns_and_respects_allow_live():
    blocked = _text("live", True, False, False, False)
    assert "REAL (LIVE)" in blocked and "ALLOW_LIVE=false: akun REAL tetap ditolak" in blocked
    allowed = _text("live", True, True, False, False)
    assert "AWAS: ALLOW_LIVE=true" in allowed


def test_lines_are_ascii_and_fit_the_banner():
    for args in [("demo", True, False, False, False), ("live", True, True, False, False), ("paper", False, False, True, None)]:
        for line in sm.describe(*args):
            assert line.isascii(), line
            assert len(line) <= 62, (len(line), line)


def test_saved_pause_state_reads_settings_row(tmp_path):
    db = tmp_path / "x.db"
    con = sqlite3.connect(str(db))
    con.execute("create table settings (key text primary key, value text)")
    con.execute("insert into settings values ('paused', ?)", (json.dumps({"value": True}),))
    con.commit()
    con.close()
    assert sm.saved_pause_state(db) is True
    con = sqlite3.connect(str(db))
    con.execute("update settings set value=?", (json.dumps({"value": False}),))
    con.commit()
    con.close()
    assert sm.saved_pause_state(db) is False
    assert sm.saved_pause_state(tmp_path / "tidak_ada.db") is None


def test_script_runs_and_never_prints_secrets():
    import subprocess

    exe = ROOT / ".venv" / "Scripts" / "python.exe"
    py = str(exe) if exe.exists() else sys.executable
    res = subprocess.run([py, str(ROOT / "backend" / "scripts" / "startup_mode.py")], capture_output=True, text=True, timeout=60)
    assert res.returncode == 0
    assert "EXECUTION_MODE=" in res.stdout and "START_PAUSED=" in res.stdout
    low = res.stdout.lower()
    for forbidden in ("api_key", "token", "password", "chat_id", "sk-"):
        assert forbidden not in low
