"""Tes pemeriksaan kebocoran rahasia di scripts/make_release.py (zip tidak boleh memuat nilai dari .env)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location("make_release", ROOT / "scripts" / "make_release.py")
mr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mr)


def _fake_root(tmp_path: Path, monkeypatch, env_text: str) -> Path:
    (tmp_path / ".env").write_text(env_text, encoding="utf-8")
    monkeypatch.setattr(mr, "ROOT", tmp_path)
    return tmp_path


def test_env_secrets_only_collects_secret_looking_keys(tmp_path, monkeypatch):
    _fake_root(tmp_path, monkeypatch, "\n".join([
        "EXECUTION_MODE=demo",
        "AUTO_EXECUTE=true",
        "OPENCODE_API_KEY=sk-abcdef123456",
        "TELEGRAM_BOT_TOKEN=123456:ABCdefGHI",
        "TELEGRAM_CHAT_ID=987654321",
        "SOME_PASSWORD=",
        "# KEY_COMMENT=tidakdipakai123",
        "MT5_LOGIN=12345678",
        "SHORT_KEY=abc",
    ]))
    secrets = mr.env_secrets()
    assert set(secrets) == {"OPENCODE_API_KEY", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "MT5_LOGIN"}


def test_find_leaks_reports_key_name_and_file_but_never_the_value(tmp_path, monkeypatch):
    _fake_root(tmp_path, monkeypatch, "OPENCODE_API_KEY=sk-abcdef123456\nTELEGRAM_CHAT_ID=987654321\n")
    clean = tmp_path / "bersih.txt"
    clean.write_text("tidak ada rahasia di sini", encoding="utf-8")
    dirty = tmp_path / "docs.md"
    dirty.write_text("catatan: kunci sk-abcdef123456 tercecer", encoding="utf-8")
    leaks = mr.find_leaks([clean, dirty], mr.env_secrets())
    assert leaks == [("OPENCODE_API_KEY", "docs.md")]
    assert "sk-abcdef123456" not in repr(leaks)


def test_no_env_means_no_scan(tmp_path, monkeypatch):
    monkeypatch.setattr(mr, "ROOT", tmp_path)
    assert mr.env_secrets() == {}
    f = tmp_path / "a.txt"
    f.write_text("apa saja", encoding="utf-8")
    assert mr.find_leaks([f], {}) == []
