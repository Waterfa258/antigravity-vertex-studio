"""Tests for settings, 0600 secrets storage, sessions, and usage tracking."""

import json
import stat
from pathlib import Path

import pytest

import settings


@pytest.fixture
def temp_data_dir(tmp_path: Path) -> Path:
    return settings.set_data_dir(tmp_path)


def test_profile_crud_and_secret_isolation(temp_data_dir: Path) -> None:
    secret_val = "AIzaSyTestSecretKey987654321"
    prof, cfg = settings.save_profile(
        {
            "label": "AI Studio Key",
            "mode": "ai_studio",
            "default_model": "gemini-4-hydrogen",
            "monthly_budget_usd": 40.0,
        },
        api_key=secret_val,
        set_active=True,
    )
    pid = prof["id"]
    assert cfg["active_profile_id"] == pid

    # settings.json must NEVER contain the raw API key
    settings_raw = (temp_data_dir / "settings.json").read_text(encoding="utf-8")
    assert secret_val not in settings_raw

    # secrets.json must store the key with 0600 permissions
    secrets_file = temp_data_dir / "secrets.json"
    assert secrets_file.exists()
    mode_bits = stat.S_IMODE(secrets_file.stat().st_mode)
    assert mode_bits == 0o600
    assert settings.get_api_key(pid) == secret_val

    # Masked profiles expose only masked token
    masked = settings.get_masked_profiles()
    assert len(masked) == 1
    assert masked[0]["has_api_key"] is True
    assert masked[0]["api_key_masked"] == "AIza••••4321"
    assert secret_val not in json.dumps(masked)

    # Updating profile without passing new api_key preserves existing secret
    updated, _ = settings.save_profile(
        {"id": pid, "label": "AI Studio Key Renamed", "mode": "ai_studio"},
        api_key=None,
    )
    assert updated["label"] == "AI Studio Key Renamed"
    assert settings.get_api_key(pid) == secret_val

    # Adding Vertex AI profile and switching by label
    v_prof, _ = settings.save_profile(
        {
            "label": "GCP Vertex Main",
            "mode": "vertex_ai",
            "project": "my-gcp-proj",
            "location": "global",
            "auth_type": "adc",
            "monthly_budget_usd": 300.0,
        },
        set_active=False,
    )
    matched, cfg_after_switch = settings.switch_active_profile("gcp vertex main")
    assert matched is not None
    assert matched["id"] == v_prof["id"]
    assert cfg_after_switch["active_profile_id"] == v_prof["id"]

    # Deleting AI Studio profile clears its secret
    settings.delete_profile(pid)
    assert settings.get_api_key(pid) == ""
    assert len(settings.load_settings()["profiles"]) == 1


def test_switching_mode_to_vertex_cleans_secret(temp_data_dir: Path) -> None:
    # Omitting monthly_budget_usd defaults to 0.0 (optional)
    p_default, _ = settings.save_profile(
        {"label": "Temp Studio", "mode": "ai_studio"},
        api_key="AIzaTemporaryKey123456",
    )
    assert p_default["monthly_budget_usd"] == 0.0
    pid = p_default["id"]
    assert settings.get_api_key(pid) == "AIzaTemporaryKey123456"

    settings.save_profile(
        {"id": pid, "label": "Converted Vertex", "mode": "vertex_ai", "project": "p1"}
    )
    assert settings.get_api_key(pid) == ""


def test_sessions_and_usage_aggregation(temp_data_dir: Path) -> None:
    p_vertex, _ = settings.save_profile(
        {"label": "Vertex Proj", "mode": "vertex_ai", "project": "p1", "monthly_budget_usd": 300.0}
    )
    p_studio, _ = settings.save_profile(
        {"label": "AI Studio Prod", "mode": "ai_studio", "monthly_budget_usd": 40.0},
        api_key="AIzaKeyABCDEFG1234",
        set_active=False,
    )

    sess = settings.get_active_session()
    assert sess["id"]
    settings.update_session_config({"temperature": 0.4, "google_search": True}, sess["id"])
    updated_sess = settings.append_session_messages(
        sess["id"],
        [
            {"role": "user", "text": "Analyze this codebase"},
            {"role": "model", "text": "Here is the summary", "model": "gemini-4-hydrogen"},
        ],
        auto_title="Analyze this codebase",
    )
    assert updated_sess["title"] == "Analyze this codebase"
    assert len(updated_sess["messages"]) == 2
    assert updated_sess["config"]["temperature"] == 0.4
    assert updated_sess["config"]["google_search"] is True

    s2 = settings.create_session("Second Chat")
    assert settings.get_active_session()["id"] == s2["id"]
    assert settings.select_session(sess["id"]) is not None
    settings.clear_session(sess["id"])
    assert settings.get_active_session()["messages"] == []

    month = settings.current_month_prefix()
    settings.append_usage_record(
        {
            "timestamp": f"{month}-05T10:00:00+00:00",
            "profile_id": p_studio["id"],
            "profile_label": p_studio["label"],
            "mode": "ai_studio",
            "model": "gemini-4-hydrogen",
            "source": "playground",
            "input_tokens": 1000,
            "output_tokens": 500,
            "thought_tokens": 200,
            "total_tokens": 1700,
            "estimated_cost_usd": 4.0,
        }
    )
    settings.append_usage_record(
        {
            "timestamp": f"{month}-06T11:00:00+00:00",
            "profile_id": p_vertex["id"],
            "profile_label": p_vertex["label"],
            "mode": "vertex_ai",
            "model": "gemini-3.8-flash",
            "source": "agent",
            "input_tokens": 2000,
            "output_tokens": 1000,
            "thought_tokens": 0,
            "total_tokens": 3000,
            "estimated_cost_usd": 0.5,
        }
    )

    summary = settings.summarize_usage(month_prefix=month)
    assert summary["totals"]["calls"] == 2
    assert summary["totals"]["playground_calls"] == 1
    assert summary["totals"]["agent_calls"] == 1
    assert summary["totals"]["total_tokens"] == 4700
    assert summary["totals"]["estimated_cost_usd"] == pytest.approx(4.5)

    studio_row = next(r for r in summary["by_profile"] if r["profile_id"] == p_studio["id"])
    assert studio_row["budget_pct"] == pytest.approx(10.0)

    settings.clear_usage_records()
    assert settings.summarize_usage(month_prefix=month)["totals"]["calls"] == 0
