"""Persistent settings, 0600 secrets storage, chat sessions, and usage tracking."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import threading
from typing import Any, Literal, Optional
import uuid

from catalog import DEFAULT_MODEL

PLUGIN_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_DATA_DIR = Path.home() / ".gemini" / "config" / "plugin-data" / "vertex-studio"
DEFAULT_MEDIA_DIR = Path.home() / "Downloads" / "vertex-studio-media"

MAX_SESSIONS = 50
MAX_MESSAGES_PER_SESSION = 120
MAX_USAGE_RECORDS = 1000
MAX_MEDIA_ITEMS = 200

_io_lock = threading.Lock()
_custom_data_dir: Optional[Path] = None

ProfileMode = Literal["vertex_ai", "ai_studio"]
VertexAuthType = Literal["adc", "service_account"]

DEFAULT_SESSION_CONFIG: dict[str, Any] = {
    "model": DEFAULT_MODEL,
    "system_instruction": "",
    "temperature": 1.0,
    "top_p": 0.95,
    "max_output_tokens": 8192,
    "thinking_level": "high",
    "include_thoughts": True,
    "json_mode": False,
    "response_schema": "",
    "google_search": False,
}


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def current_month_prefix() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m")


def set_data_dir(path: str | Path) -> Path:
    global _custom_data_dir
    _custom_data_dir = Path(path).expanduser().resolve()
    _custom_data_dir.mkdir(parents=True, exist_ok=True)
    return _custom_data_dir


def get_data_dir() -> Path:
    if _custom_data_dir is not None:
        _custom_data_dir.mkdir(parents=True, exist_ok=True)
        return _custom_data_dir
    env_dir = os.environ.get("VERTEX_STUDIO_DATA_DIR", "").strip()
    target = Path(env_dir).expanduser().resolve() if env_dir else DEFAULT_DATA_DIR
    target.mkdir(parents=True, exist_ok=True)
    return target


def _settings_path() -> Path:
    return get_data_dir() / "settings.json"


def _secrets_path() -> Path:
    return get_data_dir() / "secrets.json"


def _sessions_path() -> Path:
    return get_data_dir() / "sessions.json"


def _usage_path() -> Path:
    return get_data_dir() / "usage.json"


def _media_path() -> Path:
    return get_data_dir() / "media.json"


def _read_json_unlocked(path: Path, default: dict[str, Any]) -> dict[str, Any]:
    if not path.exists():
        return json.loads(json.dumps(default))
    try:
        raw = path.read_text(encoding="utf-8")
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            return parsed
    except Exception:
        pass
    return json.loads(json.dumps(default))


def _write_json_atomic_unlocked(
    path: Path, data: dict[str, Any], mode: Optional[int] = None
) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_name(f".{path.name}.tmp.{os.getpid()}.{threading.get_ident()}")
    payload = json.dumps(data, ensure_ascii=False, indent=2)
    tmp_path.write_text(payload, encoding="utf-8")
    if mode is not None:
        os.chmod(tmp_path, mode)
    os.replace(tmp_path, path)
    if mode is not None:
        os.chmod(path, mode)


def mask_secret(raw: str) -> str:
    val = (raw or "").strip()
    if not val:
        return ""
    if len(val) <= 8:
        return "••••"
    return f"{val[:4]}••••{val[-4:]}"


def _normalize_profile(raw: dict[str, Any]) -> dict[str, Any]:
    mode = raw.get("mode")
    if mode not in ("vertex_ai", "ai_studio"):
        mode = "vertex_ai"
    auth_type = raw.get("auth_type")
    if auth_type not in ("adc", "service_account"):
        auth_type = "adc"
    default_budget = 0.0
    try:
        budget = float(
            raw["monthly_budget_usd"]
            if raw.get("monthly_budget_usd") is not None
            else default_budget
        )
        budget = max(0.0, round(budget, 2))
    except (TypeError, ValueError):
        budget = default_budget

    now = utc_now_iso()
    return {
        "id": str(raw.get("id") or uuid.uuid4().hex[:10]).strip(),
        "label": str(raw.get("label") or "").strip()
        or ("Vertex AI" if mode == "vertex_ai" else "Google AI Studio"),
        "mode": mode,
        "project": str(raw.get("project") or "").strip(),
        "location": str(raw.get("location") or "global").strip() or "global",
        "auth_type": auth_type,
        "service_account_path": str(raw.get("service_account_path") or "").strip(),
        "default_model": str(raw.get("default_model") or DEFAULT_MODEL).strip()
        or DEFAULT_MODEL,
        "monthly_budget_usd": budget,
        "created_at": str(raw.get("created_at") or now),
        "updated_at": str(raw.get("updated_at") or now),
    }


def load_settings() -> dict[str, Any]:
    with _io_lock:
        data = _read_json_unlocked(
            _settings_path(), {"active_profile_id": None, "profiles": []}
        )
        raw_profiles = data.get("profiles") or []
        profiles = [
            _normalize_profile(p) for p in raw_profiles if isinstance(p, dict)
        ]
        active_id = data.get("active_profile_id")
        if active_id and not any(p["id"] == active_id for p in profiles):
            active_id = profiles[0]["id"] if profiles else None
        elif not active_id and profiles:
            active_id = profiles[0]["id"]
        media_dir = str(data.get("media_output_dir") or "").strip()
        return {
            "active_profile_id": active_id,
            "profiles": profiles,
            "media_output_dir": media_dir,
        }


def save_settings(settings: dict[str, Any]) -> dict[str, Any]:
    with _io_lock:
        existing = _read_json_unlocked(
            _settings_path(), {"active_profile_id": None, "profiles": [], "media_output_dir": ""}
        )
        profiles = [
            _normalize_profile(p)
            for p in (settings.get("profiles") or [])
            if isinstance(p, dict)
        ]
        active_id = settings.get("active_profile_id")
        if active_id and not any(p["id"] == active_id for p in profiles):
            active_id = profiles[0]["id"] if profiles else None
        elif not active_id and profiles:
            active_id = profiles[0]["id"]
        media_dir = (
            str(settings["media_output_dir"]).strip()
            if "media_output_dir" in settings and settings["media_output_dir"] is not None
            else str(existing.get("media_output_dir") or "").strip()
        )
        cleaned = {
            "active_profile_id": active_id,
            "profiles": profiles,
            "media_output_dir": media_dir,
        }
        _write_json_atomic_unlocked(_settings_path(), cleaned)
        return cleaned


def get_media_output_dir() -> Path:
    settings = load_settings()
    raw = str(settings.get("media_output_dir") or "").strip()
    target = Path(raw).expanduser().resolve() if raw else DEFAULT_MEDIA_DIR
    return target


def set_media_output_dir(output_dir: str) -> Path:
    cleaned = str(output_dir or "").strip()
    target = Path(cleaned).expanduser().resolve() if cleaned else DEFAULT_MEDIA_DIR
    target.mkdir(parents=True, exist_ok=True)
    settings = load_settings()
    settings["media_output_dir"] = str(target)
    save_settings(settings)
    return target


def _load_secrets_unlocked() -> dict[str, Any]:
    data = _read_json_unlocked(_secrets_path(), {"api_keys": {}})
    keys = data.get("api_keys")
    if not isinstance(keys, dict):
        keys = {}
    return {"api_keys": {str(k): str(v) for k, v in keys.items() if v}}


def get_api_key(profile_id: str) -> str:
    if not profile_id:
        return ""
    with _io_lock:
        secrets = _load_secrets_unlocked()
        return str(secrets["api_keys"].get(profile_id, "") or "")


def set_api_key(profile_id: str, api_key: str) -> None:
    if not profile_id:
        return
    with _io_lock:
        secrets = _load_secrets_unlocked()
        val = (api_key or "").strip()
        if val:
            secrets["api_keys"][profile_id] = val
        else:
            secrets["api_keys"].pop(profile_id, None)
        _write_json_atomic_unlocked(_secrets_path(), secrets, mode=0o600)


def delete_api_key(profile_id: str) -> None:
    if not profile_id:
        return
    with _io_lock:
        secrets = _load_secrets_unlocked()
        if profile_id in secrets["api_keys"]:
            secrets["api_keys"].pop(profile_id, None)
            _write_json_atomic_unlocked(_secrets_path(), secrets, mode=0o600)


def save_profile(
    profile_data: dict[str, Any],
    api_key: Optional[str] = None,
    set_active: bool = True,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Create or update a profile. Empty api_key on update preserves existing secret."""
    settings = load_settings()
    profiles: list[dict[str, Any]] = settings["profiles"]
    pid = str(profile_data.get("id") or "").strip()
    existing_idx = next((i for i, p in enumerate(profiles) if p["id"] == pid), None)
    now = utc_now_iso()

    if existing_idx is not None:
        merged = {**profiles[existing_idx], **profile_data, "updated_at": now}
        normalized = _normalize_profile(merged)
        profiles[existing_idx] = normalized
    else:
        raw = {
            **profile_data,
            "id": pid or uuid.uuid4().hex[:10],
            "created_at": now,
            "updated_at": now,
        }
        normalized = _normalize_profile(raw)
        profiles.append(normalized)

    if set_active or not settings.get("active_profile_id"):
        settings["active_profile_id"] = normalized["id"]

    saved_settings = save_settings(settings)

    if normalized["mode"] == "ai_studio":
        if api_key is not None and api_key.strip():
            set_api_key(normalized["id"], api_key.strip())
    else:
        # Clean up any leftover API key if profile switched to vertex_ai
        if existing_idx is not None:
            delete_api_key(normalized["id"])

    return normalized, saved_settings


def delete_profile(profile_id: str) -> dict[str, Any]:
    settings = load_settings()
    profiles = [p for p in settings["profiles"] if p["id"] != profile_id]
    active_id = settings.get("active_profile_id")
    if active_id == profile_id:
        active_id = profiles[0]["id"] if profiles else None
    saved = save_settings({"active_profile_id": active_id, "profiles": profiles})
    delete_api_key(profile_id)
    return saved


def switch_active_profile(target: str) -> tuple[Optional[dict[str, Any]], dict[str, Any]]:
    """Switch active profile by ID or case-insensitive label."""
    settings = load_settings()
    needle = (target or "").strip()
    if not needle:
        return None, settings
    matched = next((p for p in settings["profiles"] if p["id"] == needle), None)
    if matched is None:
        matched = next(
            (p for p in settings["profiles"] if p["label"].lower() == needle.lower()),
            None,
        )
    if matched is None:
        return None, settings
    settings["active_profile_id"] = matched["id"]
    saved = save_settings(settings)
    return matched, saved


def resolve_profile(profile_ref: str = "") -> Optional[dict[str, Any]]:
    settings = load_settings()
    profiles = settings["profiles"]
    if not profiles:
        return None
    needle = (profile_ref or "").strip()
    if needle:
        found = next((p for p in profiles if p["id"] == needle), None)
        if found is None:
            found = next(
                (p for p in profiles if p["label"].lower() == needle.lower()), None
            )
        return found
    active_id = settings.get("active_profile_id")
    return next((p for p in profiles if p["id"] == active_id), profiles[0])


def get_masked_profiles(settings: Optional[dict[str, Any]] = None) -> list[dict[str, Any]]:
    cfg = settings or load_settings()
    with _io_lock:
        api_keys = _load_secrets_unlocked()["api_keys"]

    active_id = cfg.get("active_profile_id")
    result: list[dict[str, Any]] = []
    for p in cfg.get("profiles") or []:
        pid = p["id"]
        raw_key = api_keys.get(pid, "")
        sa_path = p.get("service_account_path") or ""
        sa_exists = False
        if p["mode"] == "vertex_ai" and p["auth_type"] == "service_account" and sa_path:
            try:
                sa_exists = Path(sa_path).expanduser().is_file()
            except OSError:
                sa_exists = False
        result.append(
            {
                **p,
                "is_active": pid == active_id,
                "has_api_key": bool(raw_key),
                "api_key_masked": mask_secret(raw_key),
                "service_account_exists": sa_exists,
            }
        )
    return result


def detect_local_env_hints() -> dict[str, Any]:
    """Safely detect local ADC / env vars without exposing raw secrets."""
    adc_env = os.environ.get("GOOGLE_APPLICATION_CREDENTIALS", "").strip()
    adc_default = Path.home() / ".config" / "gcloud" / "application_default_credentials.json"
    adc_file_exists = False
    adc_path_hint = ""
    try:
        if adc_env and Path(adc_env).expanduser().is_file():
            adc_file_exists = True
            adc_path_hint = adc_env
        elif adc_default.is_file():
            adc_file_exists = True
            adc_path_hint = str(adc_default)
    except OSError:
        pass

    env_project = (
        os.environ.get("GOOGLE_CLOUD_PROJECT", "").strip()
        or os.environ.get("GCLOUD_PROJECT", "").strip()
    )
    env_location = os.environ.get("GOOGLE_CLOUD_LOCATION", "").strip()
    has_env_gemini_key = bool(
        os.environ.get("GEMINI_API_KEY", "").strip()
        or os.environ.get("GOOGLE_API_KEY", "").strip()
    )
    return {
        "adc_file_exists": adc_file_exists,
        "adc_path_hint": adc_path_hint,
        "env_project": env_project,
        "env_location": env_location,
        "has_env_gemini_key": has_env_gemini_key,
    }


def _normalize_session_config(raw: Optional[dict[str, Any]], default_model: str = DEFAULT_MODEL) -> dict[str, Any]:
    cfg = dict(DEFAULT_SESSION_CONFIG)
    cfg["model"] = default_model or DEFAULT_MODEL
    if not isinstance(raw, dict):
        return cfg
    for key in cfg:
        if key in raw and raw[key] is not None:
            cfg[key] = raw[key]
    cfg["model"] = str(cfg["model"] or DEFAULT_MODEL).strip() or DEFAULT_MODEL
    cfg["system_instruction"] = str(cfg["system_instruction"] or "")
    cfg["response_schema"] = str(cfg["response_schema"] or "")
    try:
        cfg["temperature"] = min(2.0, max(0.0, float(cfg["temperature"])))
    except (TypeError, ValueError):
        cfg["temperature"] = 1.0
    try:
        cfg["top_p"] = min(1.0, max(0.0, float(cfg["top_p"])))
    except (TypeError, ValueError):
        cfg["top_p"] = 0.95
    try:
        cfg["max_output_tokens"] = min(65536, max(1, int(cfg["max_output_tokens"])))
    except (TypeError, ValueError):
        cfg["max_output_tokens"] = 8192
    cfg["include_thoughts"] = bool(cfg["include_thoughts"])
    cfg["json_mode"] = bool(cfg["json_mode"])
    cfg["google_search"] = bool(cfg["google_search"])
    cfg["thinking_level"] = str(cfg["thinking_level"] or "").strip().lower()
    return cfg


def _new_session_dict(title: str = "新对话", default_model: str = DEFAULT_MODEL) -> dict[str, Any]:
    now = utc_now_iso()
    return {
        "id": uuid.uuid4().hex[:10],
        "title": (title or "新对话").strip()[:80],
        "created_at": now,
        "updated_at": now,
        "config": _normalize_session_config(None, default_model=default_model),
        "messages": [],
    }


def _load_sessions_unlocked() -> dict[str, Any]:
    data = _read_json_unlocked(_sessions_path(), {"active_session_id": None, "sessions": []})
    sessions = [s for s in (data.get("sessions") or []) if isinstance(s, dict) and s.get("id")]
    if not sessions:
        settings = _read_json_unlocked(_settings_path(), {"active_profile_id": None, "profiles": []})
        default_model = DEFAULT_MODEL
        active_pid = settings.get("active_profile_id")
        for p in settings.get("profiles") or []:
            if isinstance(p, dict) and p.get("id") == active_pid:
                default_model = str(p.get("default_model") or DEFAULT_MODEL)
                break
        fresh = _new_session_dict(default_model=default_model)
        sessions = [fresh]
        active_sid = fresh["id"]
        _write_json_atomic_unlocked(
            _sessions_path(), {"active_session_id": active_sid, "sessions": sessions}
        )
        return {"active_session_id": active_sid, "sessions": sessions}

    active_sid = data.get("active_session_id")
    if not active_sid or not any(s["id"] == active_sid for s in sessions):
        active_sid = sessions[0]["id"]
    return {"active_session_id": active_sid, "sessions": sessions[:MAX_SESSIONS]}


def get_active_session() -> dict[str, Any]:
    with _io_lock:
        store = _load_sessions_unlocked()
        active_sid = store["active_session_id"]
        sess = next((s for s in store["sessions"] if s["id"] == active_sid), store["sessions"][0])
        sess["config"] = _normalize_session_config(sess.get("config"))
        sess["messages"] = list(sess.get("messages") or [])
        return sess


def list_sessions_summary() -> tuple[str, list[dict[str, Any]]]:
    with _io_lock:
        store = _load_sessions_unlocked()
        summaries = [
            {
                "id": s["id"],
                "title": s.get("title") or "新对话",
                "message_count": len(s.get("messages") or []),
                "updated_at": s.get("updated_at") or s.get("created_at"),
                "model": (s.get("config") or {}).get("model", DEFAULT_MODEL),
            }
            for s in store["sessions"]
        ]
        return str(store["active_session_id"]), summaries


def create_session(title: str = "新对话", default_model: str = DEFAULT_MODEL) -> dict[str, Any]:
    with _io_lock:
        store = _load_sessions_unlocked()
        fresh = _new_session_dict(title=title, default_model=default_model)
        sessions = [fresh] + store["sessions"]
        store["sessions"] = sessions[:MAX_SESSIONS]
        store["active_session_id"] = fresh["id"]
        _write_json_atomic_unlocked(_sessions_path(), store)
        return fresh


def select_session(session_id: str) -> Optional[dict[str, Any]]:
    with _io_lock:
        store = _load_sessions_unlocked()
        target = next((s for s in store["sessions"] if s["id"] == session_id), None)
        if target is None:
            return None
        store["active_session_id"] = session_id
        _write_json_atomic_unlocked(_sessions_path(), store)
        target["config"] = _normalize_session_config(target.get("config"))
        return target


def clear_session(session_id: Optional[str] = None) -> dict[str, Any]:
    with _io_lock:
        store = _load_sessions_unlocked()
        sid = session_id or store["active_session_id"]
        target = next((s for s in store["sessions"] if s["id"] == sid), store["sessions"][0])
        target["messages"] = []
        target["title"] = "新对话"
        target["updated_at"] = utc_now_iso()
        _write_json_atomic_unlocked(_sessions_path(), store)
        target["config"] = _normalize_session_config(target.get("config"))
        return target


def delete_session(session_id: str) -> dict[str, Any]:
    with _io_lock:
        store = _load_sessions_unlocked()
        remaining = [s for s in store["sessions"] if s["id"] != session_id]
        if not remaining:
            remaining = [_new_session_dict()]
        if store["active_session_id"] == session_id or not any(
            s["id"] == store["active_session_id"] for s in remaining
        ):
            store["active_session_id"] = remaining[0]["id"]
        store["sessions"] = remaining[:MAX_SESSIONS]
        _write_json_atomic_unlocked(_sessions_path(), store)
        return next(s for s in store["sessions"] if s["id"] == store["active_session_id"])


def update_session_config(
    config_patch: dict[str, Any], session_id: Optional[str] = None
) -> dict[str, Any]:
    with _io_lock:
        store = _load_sessions_unlocked()
        sid = session_id or store["active_session_id"]
        target = next((s for s in store["sessions"] if s["id"] == sid), store["sessions"][0])
        merged = {**(target.get("config") or {}), **(config_patch or {})}
        target["config"] = _normalize_session_config(merged)
        target["updated_at"] = utc_now_iso()
        _write_json_atomic_unlocked(_sessions_path(), store)
        return target


def append_session_messages(
    session_id: str,
    new_messages: list[dict[str, Any]],
    auto_title: Optional[str] = None,
) -> dict[str, Any]:
    with _io_lock:
        store = _load_sessions_unlocked()
        target = next((s for s in store["sessions"] if s["id"] == session_id), None)
        if target is None:
            target = store["sessions"][0]
        msgs = list(target.get("messages") or [])
        for msg in new_messages:
            cleaned = dict(msg)
            cleaned.setdefault("id", uuid.uuid4().hex[:10])
            cleaned.setdefault("timestamp", utc_now_iso())
            msgs.append(cleaned)
        target["messages"] = msgs[-MAX_MESSAGES_PER_SESSION:]
        if auto_title and (not target.get("title") or target.get("title") == "新对话"):
            target["title"] = auto_title.strip().splitlines()[0][:40] or "新对话"
        target["updated_at"] = utc_now_iso()
        # Move active session near top
        store["sessions"] = [target] + [
            s for s in store["sessions"] if s["id"] != target["id"]
        ]
        store["active_session_id"] = target["id"]
        _write_json_atomic_unlocked(_sessions_path(), store)
        return target


def append_usage_record(record: dict[str, Any]) -> dict[str, Any]:
    with _io_lock:
        store = _read_json_unlocked(_usage_path(), {"records": []})
        records = [r for r in (store.get("records") or []) if isinstance(r, dict)]
        entry = {
            "id": record.get("id") or uuid.uuid4().hex[:10],
            "timestamp": record.get("timestamp") or utc_now_iso(),
            "profile_id": str(record.get("profile_id") or ""),
            "profile_label": str(record.get("profile_label") or ""),
            "mode": str(record.get("mode") or "vertex_ai"),
            "model": str(record.get("model") or DEFAULT_MODEL),
            "source": str(record.get("source") or "playground"),
            "input_tokens": int(record.get("input_tokens") or 0),
            "output_tokens": int(record.get("output_tokens") or 0),
            "thought_tokens": int(record.get("thought_tokens") or 0),
            "cached_tokens": int(record.get("cached_tokens") or 0),
            "total_tokens": int(record.get("total_tokens") or 0),
            "estimated_cost_usd": round(float(record.get("estimated_cost_usd") or 0.0), 6),
            "latency_ms": int(record.get("latency_ms") or 0),
            "ok": bool(record.get("ok", True)),
            "prompt_preview": str(record.get("prompt_preview") or "")[:140],
        }
        records.append(entry)
        store["records"] = records[-MAX_USAGE_RECORDS:]
        _write_json_atomic_unlocked(_usage_path(), store)
        return entry


def clear_usage_records() -> None:
    with _io_lock:
        _write_json_atomic_unlocked(_usage_path(), {"records": []})


def summarize_usage(
    settings: Optional[dict[str, Any]] = None,
    month_prefix: Optional[str] = None,
) -> dict[str, Any]:
    cfg = settings or load_settings()
    month = month_prefix or current_month_prefix()
    with _io_lock:
        store = _read_json_unlocked(_usage_path(), {"records": []})
        all_records = [r for r in (store.get("records") or []) if isinstance(r, dict)]

    month_records = [
        r for r in all_records if str(r.get("timestamp") or "").startswith(month)
    ]

    totals = {
        "calls": 0,
        "playground_calls": 0,
        "media_calls": 0,
        "agent_calls": 0,
        "input_tokens": 0,
        "output_tokens": 0,
        "thought_tokens": 0,
        "cached_tokens": 0,
        "total_tokens": 0,
        "estimated_cost_usd": 0.0,
    }

    profile_map: dict[str, dict[str, Any]] = {}
    for p in cfg.get("profiles") or []:
        profile_map[p["id"]] = {
            "profile_id": p["id"],
            "profile_label": p["label"],
            "mode": p["mode"],
            "calls": 0,
            "total_tokens": 0,
            "estimated_cost_usd": 0.0,
            "monthly_budget_usd": float(p.get("monthly_budget_usd") or 0.0),
            "budget_pct": 0.0,
        }

    model_map: dict[str, dict[str, Any]] = {}

    for r in month_records:
        in_t = int(r.get("input_tokens") or 0)
        out_t = int(r.get("output_tokens") or 0)
        th_t = int(r.get("thought_tokens") or 0)
        ca_t = int(r.get("cached_tokens") or 0)
        tot_t = int(r.get("total_tokens") or (in_t + out_t + th_t))
        cost = float(r.get("estimated_cost_usd") or 0.0)
        src = str(r.get("source") or "playground")

        totals["calls"] += 1
        if src == "agent":
            totals["agent_calls"] += 1
        elif src == "media_studio":
            totals["media_calls"] += 1
        else:
            totals["playground_calls"] += 1
        totals["input_tokens"] += in_t
        totals["output_tokens"] += out_t
        totals["thought_tokens"] += th_t
        totals["cached_tokens"] += ca_t
        totals["total_tokens"] += tot_t
        totals["estimated_cost_usd"] = round(totals["estimated_cost_usd"] + cost, 6)

        pid = str(r.get("profile_id") or "_unknown")
        if pid not in profile_map:
            profile_map[pid] = {
                "profile_id": pid,
                "profile_label": str(r.get("profile_label") or pid),
                "mode": str(r.get("mode") or "vertex_ai"),
                "calls": 0,
                "total_tokens": 0,
                "estimated_cost_usd": 0.0,
                "monthly_budget_usd": 0.0,
                "budget_pct": 0.0,
            }
        pb = profile_map[pid]
        pb["calls"] += 1
        pb["total_tokens"] += tot_t
        pb["estimated_cost_usd"] = round(pb["estimated_cost_usd"] + cost, 6)

        mid = str(r.get("model") or DEFAULT_MODEL)
        if mid not in model_map:
            model_map[mid] = {
                "model": mid,
                "calls": 0,
                "input_tokens": 0,
                "output_tokens": 0,
                "thought_tokens": 0,
                "total_tokens": 0,
                "estimated_cost_usd": 0.0,
            }
        mb = model_map[mid]
        mb["calls"] += 1
        mb["input_tokens"] += in_t
        mb["output_tokens"] += out_t
        mb["thought_tokens"] += th_t
        mb["total_tokens"] += tot_t
        mb["estimated_cost_usd"] = round(mb["estimated_cost_usd"] + cost, 6)

    for pb in profile_map.values():
        budget = float(pb.get("monthly_budget_usd") or 0.0)
        pb["budget_pct"] = (
            round((pb["estimated_cost_usd"] / budget) * 100.0, 1) if budget > 0 else 0.0
        )

    by_profile = sorted(
        profile_map.values(),
        key=lambda x: (-x["estimated_cost_usd"], -x["calls"], x["profile_label"]),
    )
    by_model = sorted(
        model_map.values(),
        key=lambda x: (-x["estimated_cost_usd"], -x["calls"], x["model"]),
    )
    recent_records = list(reversed(all_records[-50:]))

    return {
        "month": month,
        "totals": totals,
        "by_profile": by_profile,
        "by_model": by_model,
        "recent_records": recent_records,
    }


def list_media_items() -> list[dict[str, Any]]:
    with _io_lock:
        store = _read_json_unlocked(_media_path(), {"items": []})
        items = [x for x in (store.get("items") or []) if isinstance(x, dict) and x.get("id")]
    enriched: list[dict[str, Any]] = []
    for item in reversed(items):
        fp = str(item.get("file_path") or "")
        exists = False
        if fp:
            try:
                exists = Path(fp).is_file()
            except OSError:
                exists = False
        enriched.append({**item, "file_exists": exists})
    return enriched


def append_media_item(item: dict[str, Any]) -> dict[str, Any]:
    with _io_lock:
        store = _read_json_unlocked(_media_path(), {"items": []})
        items = [x for x in (store.get("items") or []) if isinstance(x, dict) and x.get("id")]
        entry = {
            "id": str(item.get("id") or uuid.uuid4().hex[:12]),
            "kind": str(item.get("kind") or "image"),
            "model": str(item.get("model") or ""),
            "mode": str(item.get("mode") or "vertex_ai"),
            "profile_id": str(item.get("profile_id") or ""),
            "profile_label": str(item.get("profile_label") or ""),
            "prompt": str(item.get("prompt") or "")[:600],
            "file_path": str(item.get("file_path") or ""),
            "filename": str(item.get("filename") or ""),
            "mime_type": str(item.get("mime_type") or ""),
            "size_bytes": int(item.get("size_bytes") or 0),
            "aspect_ratio": str(item.get("aspect_ratio") or ""),
            "resolution": str(item.get("resolution") or ""),
            "duration_sec": int(item.get("duration_sec") or 0),
            "interaction_id": str(item.get("interaction_id") or ""),
            "lyrics": str(item.get("lyrics") or "")[:4000],
            "cost_usd": round(float(item.get("cost_usd") or 0.0), 6),
            "created_at": str(item.get("created_at") or utc_now_iso()),
        }
        items.append(entry)
        store["items"] = items[-MAX_MEDIA_ITEMS:]
        _write_json_atomic_unlocked(_media_path(), store)
        return {**entry, "file_exists": bool(entry["file_path"])}


def get_media_item(media_id: str) -> Optional[dict[str, Any]]:
    needle = (media_id or "").strip()
    if not needle:
        return None
    with _io_lock:
        store = _read_json_unlocked(_media_path(), {"items": []})
        items = [x for x in (store.get("items") or []) if isinstance(x, dict)]
    for item in items:
        if item.get("id") == needle:
            return dict(item)
    return None


def delete_media_item(media_id: str, delete_file: bool = False) -> bool:
    needle = (media_id or "").strip()
    if not needle:
        return False
    removed: Optional[dict[str, Any]] = None
    with _io_lock:
        store = _read_json_unlocked(_media_path(), {"items": []})
        items = [x for x in (store.get("items") or []) if isinstance(x, dict)]
        kept: list[dict[str, Any]] = []
        for item in items:
            if item.get("id") == needle and removed is None:
                removed = item
            else:
                kept.append(item)
        if removed is None:
            return False
        store["items"] = kept
        _write_json_atomic_unlocked(_media_path(), store)

    if delete_file and removed.get("file_path"):
        try:
            p = Path(str(removed["file_path"]))
            if p.is_file():
                p.unlink()
        except OSError:
            pass
    return True
