from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app import config as config_mod  # noqa: E402
from app import mt5_client as mt5_mod  # noqa: E402
from app.agents import hunter as hunter_mod  # noqa: E402


class _FakeMT5:
    def __init__(self) -> None:
        self.symbols_get_calls = 0

    def symbol_info(self, name):
        return SimpleNamespace(visible=True) if name == "EURUSD" else None

    def symbol_select(self, name, enable):
        return True

    def symbols_get(self):
        self.symbols_get_calls += 1
        return [SimpleNamespace(name="EURUSD")]


def test_missing_symbol_is_negative_cached(monkeypatch):
    fake = _FakeMT5()
    monkeypatch.setattr(mt5_mod, "mt5", fake)
    client = mt5_mod.MT5Client()

    assert client.resolve_symbol("DXY") is None
    assert client.resolve_symbol("DXY") is None
    assert client.resolve_symbol("DXY") is None
    # Pencarian penuh symbols_get() hanya sekali selama TTL.
    assert fake.symbols_get_calls == 1
    assert client.resolve_symbol("EURUSD") == "EURUSD"

    # Setelah TTL habis, simbol dicek ulang.
    client._missing["DXY"] -= client.MISSING_SYMBOL_TTL + 1
    assert client.resolve_symbol("DXY") is None
    assert fake.symbols_get_calls == 2


def test_hunter_management_follows_risk_config(monkeypatch):
    cfg = config_mod.RiskConfig(risk={"be_at_r": 0.6, "tp1_r": 0.8, "tp1_percent": 40, "time_stop_minutes": 15})
    monkeypatch.setattr(hunter_mod, "get_risk_config", lambda: cfg)
    mgmt = hunter_mod._management_from_config()
    assert mgmt["breakeven_at_r"] == 0.6
    assert mgmt["partial_at_r"] == 0.8
    assert mgmt["partial_tp_percent"] == 40.0
    assert mgmt["time_stop_minutes"] == 15.0
    # Key yang tidak ada di config memakai default lama.
    assert mgmt["trail_after_r"] == 1.0
    assert mgmt["hard_time_stop_minutes"] == 20.0


def test_hunter_management_defaults_match_repo_config():
    mgmt = hunter_mod._management_from_config()
    assert mgmt == {
        "breakeven_at_r": 0.5,
        "be_buffer_pips": 0.5,
        "partial_at_r": 0.7,
        "partial_tp_percent": 50.0,
        "trail_atr_mult": 1.1,
        "trail_after_r": 1.0,
        "time_stop_minutes": 12.0,
        "hard_time_stop_minutes": 20.0,
    }


def test_save_agents_config_merges_per_agent(tmp_path, monkeypatch):
    (tmp_path / "agents.yaml").write_text(
        yaml.safe_dump(
            {
                "agents": {"macro": {"name": "M", "model": "a", "timeout_seconds": 90}},
                "pipeline": {"scan_interval_seconds": 15},
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(config_mod, "CONFIG_DIR", tmp_path)
    try:
        config_mod.save_agents_config({"agents": {"macro": {"model": "b"}}})
        saved = yaml.safe_load((tmp_path / "agents.yaml").read_text(encoding="utf-8"))
        assert saved["agents"]["macro"] == {"name": "M", "model": "b", "timeout_seconds": 90}
        assert saved["pipeline"]["scan_interval_seconds"] == 15
    finally:
        config_mod.get_agents_config.cache_clear()
