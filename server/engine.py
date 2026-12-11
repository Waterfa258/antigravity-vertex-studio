"""Unified Google GenAI engine supporting Vertex AI (ADC / Service Account) and AI Studio (API Key)."""

import base64
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
import json
import mimetypes
import os
from pathlib import Path
import threading
import time
from typing import Any, Callable, Optional
import uuid

import google.auth
from google.auth.exceptions import DefaultCredentialsError
from google.genai import Client, types
from google.oauth2 import service_account

from catalog import DEFAULT_MODEL, MODEL_CATALOG, estimate_cost_usd, normalize_model_id

CLOUD_PLATFORM_SCOPE = "https://www.googleapis.com/auth/cloud-platform"
MAX_LOCAL_FILE_BYTES = 15 * 1024 * 1024
MAX_INLINE_ATTACHMENT_BYTES = 12 * 1024 * 1024
MAX_STORED_JOBS = 80

TEXT_EXTENSIONS = {
    ".py", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".md", ".markdown",
    ".txt", ".json", ".jsonl", ".yaml", ".yml", ".toml", ".csv", ".tsv",
    ".html", ".htm", ".css", ".scss", ".less", ".sql", ".sh", ".bash", ".zsh",
    ".rs", ".go", ".java", ".kt", ".swift", ".c", ".cc", ".cpp", ".h", ".hpp",
    ".xml", ".ini", ".cfg", ".conf", ".log", ".r", ".jl", ".tex", ".bib",
}

_THINKING_LEVEL_MAP = {
    "minimal": types.ThinkingLevel.MINIMAL,
    "low": types.ThinkingLevel.LOW,
    "medium": types.ThinkingLevel.MEDIUM,
    "high": types.ThinkingLevel.HIGH,
    "xhigh": types.ThinkingLevel.XHIGH,
}


class EngineConfigError(ValueError):
    """Raised when profile credentials or parameters are invalid or incomplete."""


def _is_text_file(path: Path, mime_type: str) -> bool:
    if path.suffix.lower() in TEXT_EXTENSIONS:
        return True
    if mime_type and (
        mime_type.startswith("text/")
        or mime_type in ("application/json", "application/xml", "application/javascript")
    ):
        return True
    return False


def _read_file_part(file_path: str) -> tuple[types.Part, dict[str, Any]]:
    p = Path(file_path).expanduser()
    if not p.is_file():
        raise EngineConfigError(f"找不到本地文件：{file_path}")
    size = p.stat().st_size
    if size > MAX_LOCAL_FILE_BYTES:
        raise EngineConfigError(
            f"文件 {p.name} 过大（{size / (1024 * 1024):.1f} MiB），当前单文件上限为 15 MiB。"
        )
    guessed, _ = mimetypes.guess_type(str(p))
    mime_type = guessed or "application/octet-stream"
    raw = p.read_bytes()
    if _is_text_file(p, mime_type):
        text = raw.decode("utf-8", errors="replace")
        part = types.Part.from_text(text=f"[File: {p.name}]\n```\n{text}\n```")
        meta = {"name": p.name, "mime_type": "text/plain", "size_bytes": size}
    else:
        part = types.Part.from_bytes(data=raw, mime_type=mime_type)
        meta = {"name": p.name, "mime_type": mime_type, "size_bytes": size}
    return part, meta


def _read_inline_attachment(item: dict[str, Any]) -> tuple[types.Part, dict[str, Any]]:
    name = str(item.get("name") or "attachment").strip() or "attachment"
    mime_type = str(item.get("mime_type") or "").strip()
    b64 = str(item.get("data_base64") or "").strip()
    if not b64:
        raise EngineConfigError(f"附件 {name} 内容为空。")
    try:
        raw = base64.b64decode(b64, validate=True)
    except Exception as exc:
        raise EngineConfigError(f"附件 {name} Base64 解码失败：{exc}") from exc
    if len(raw) > MAX_INLINE_ATTACHMENT_BYTES:
        raise EngineConfigError(
            f"附件 {name} 过大（{len(raw) / (1024 * 1024):.1f} MiB），单附件上限为 12 MiB。"
        )
    if not mime_type:
        guessed, _ = mimetypes.guess_type(name)
        mime_type = guessed or "application/octet-stream"

    ext = Path(name).suffix.lower()
    if ext in TEXT_EXTENSIONS or mime_type.startswith("text/") or mime_type == "application/json":
        text = raw.decode("utf-8", errors="replace")
        part = types.Part.from_text(text=f"[Attachment: {name}]\n```\n{text}\n```")
    else:
        part = types.Part.from_bytes(data=raw, mime_type=mime_type)

    return part, {"name": name, "mime_type": mime_type, "size_bytes": len(raw)}


def build_contents(
    prompt: str,
    history: Optional[list[dict[str, Any]]] = None,
    file_paths: Optional[list[str]] = None,
    attachments: Optional[list[dict[str, Any]]] = None,
) -> tuple[list[types.Content], list[dict[str, Any]]]:
    """Build multi-turn SDK Content list and attachment metadata."""
    contents: list[types.Content] = []
    for msg in history or []:
        role_raw = str(msg.get("role") or "").strip().lower()
        role = "model" if role_raw in ("model", "assistant") else "user"
        text = str(msg.get("text") or "").strip()
        if not text:
            continue
        contents.append(types.Content(role=role, parts=[types.Part.from_text(text=text)]))

    user_parts: list[types.Part] = []
    att_meta: list[dict[str, Any]] = []

    for fp in file_paths or []:
        if fp and str(fp).strip():
            part, meta = _read_file_part(str(fp).strip())
            user_parts.append(part)
            att_meta.append(meta)

    for att in attachments or []:
        if isinstance(att, dict):
            part, meta = _read_inline_attachment(att)
            user_parts.append(part)
            att_meta.append(meta)

    prompt_text = str(prompt or "").strip()
    if prompt_text:
        user_parts.append(types.Part.from_text(text=prompt_text))

    if not user_parts:
        raise EngineConfigError("请输入提示词或附加至少一个文件。")

    contents.append(types.Content(role="user", parts=user_parts))
    return contents, att_meta


def build_generate_config(
    *,
    system_instruction: str = "",
    temperature: Optional[float] = None,
    top_p: Optional[float] = None,
    max_output_tokens: Optional[int] = None,
    thinking_level: str = "",
    include_thoughts: bool = False,
    json_mode: bool = False,
    response_schema: str = "",
    google_search: bool = False,
) -> Optional[types.GenerateContentConfig]:
    """Build GenerateContentConfig using verified google-genai 3.x fields."""
    kwargs: dict[str, Any] = {}
    if system_instruction and system_instruction.strip():
        kwargs["system_instruction"] = system_instruction.strip()
    if temperature is not None:
        kwargs["temperature"] = float(temperature)
    if top_p is not None:
        kwargs["top_p"] = float(top_p)
    if max_output_tokens is not None:
        kwargs["max_output_tokens"] = int(max_output_tokens)

    schema_text = (response_schema or "").strip()
    if schema_text:
        try:
            parsed_schema = json.loads(schema_text)
        except json.JSONDecodeError as exc:
            raise EngineConfigError(f"JSON Schema 格式无效：{exc}") from exc
        kwargs["response_mime_type"] = "application/json"
        kwargs["response_json_schema"] = parsed_schema
    elif json_mode:
        kwargs["response_mime_type"] = "application/json"

    if google_search:
        kwargs["tools"] = [types.Tool(google_search=types.GoogleSearch())]

    level_norm = (thinking_level or "").strip().lower()
    thinking_kwargs: dict[str, Any] = {}
    if level_norm and level_norm != "auto":
        enum_val = _THINKING_LEVEL_MAP.get(level_norm)
        if enum_val is None:
            raise EngineConfigError(
                f"不支持的 thinking_level '{thinking_level}'，可选：minimal, low, medium, high, xhigh。"
            )
        thinking_kwargs["thinking_level"] = enum_val
    if include_thoughts:
        thinking_kwargs["include_thoughts"] = True
    if thinking_kwargs:
        kwargs["thinking_config"] = types.ThinkingConfig(**thinking_kwargs)

    if not kwargs:
        return None
    return types.GenerateContentConfig(**kwargs)


def extract_usage(response: Any) -> dict[str, int]:
    meta = getattr(response, "usage_metadata", None)
    if meta is None:
        return {
            "input_tokens": 0,
            "output_tokens": 0,
            "thought_tokens": 0,
            "cached_tokens": 0,
            "total_tokens": 0,
        }
    in_t = int(getattr(meta, "prompt_token_count", 0) or 0)
    out_t = int(getattr(meta, "candidates_token_count", 0) or 0)
    th_t = int(getattr(meta, "thoughts_token_count", 0) or 0)
    ca_t = int(getattr(meta, "cached_content_token_count", 0) or 0)
    tot_t = int(getattr(meta, "total_token_count", 0) or (in_t + out_t + th_t))
    return {
        "input_tokens": in_t,
        "output_tokens": out_t,
        "thought_tokens": th_t,
        "cached_tokens": ca_t,
        "total_tokens": tot_t,
    }


def extract_grounding_sources(response: Any) -> list[dict[str, str]]:
    sources: list[dict[str, str]] = []
    seen: set[str] = set()
    candidates = getattr(response, "candidates", None) or []
    for cand in candidates:
        gm = getattr(cand, "grounding_metadata", None)
        if gm is None:
            continue
        chunks = getattr(gm, "grounding_chunks", None) or []
        for ch in chunks:
            web = getattr(ch, "web", None)
            if web is None:
                continue
            uri = str(getattr(web, "uri", "") or "").strip()
            title = str(getattr(web, "title", "") or uri).strip()
            if uri and uri not in seen:
                seen.add(uri)
                sources.append({"title": title, "uri": uri})
    return sources


def extract_text_and_thought(response: Any) -> tuple[str, str]:
    text_parts: list[str] = []
    thought_parts: list[str] = []
    candidates = getattr(response, "candidates", None) or []
    if candidates:
        content = getattr(candidates[0], "content", None)
        parts = getattr(content, "parts", None) or []
        for part in parts:
            txt = getattr(part, "text", None)
            if not txt:
                continue
            if getattr(part, "thought", False):
                thought_parts.append(str(txt))
            else:
                text_parts.append(str(txt))
    if not text_parts and not thought_parts:
        fallback = getattr(response, "text", None)
        if fallback:
            text_parts.append(str(fallback))
    return "".join(text_parts), "".join(thought_parts)


def _friendly_api_error(exc: Exception, mode: str, project: str = "", location: str = "") -> str:
    msg = str(exc)
    lower = msg.lower()
    if "application default credentials" in lower or "defaultcredentialserror" in lower:
        return (
            "未检测到本地 Google Cloud ADC 凭证。请在终端执行 "
            "`gcloud auth application-default login` 后重试，或改用 Service Account JSON 密钥。"
        )
    if "403" in lower or "permission" in lower or "aiplatform.googleapis.com" in lower:
        proj_hint = f" --project {project}" if project else ""
        return (
            f"Vertex AI 权限或 API 未开启（{msg}）。请检查当前项目是否已启用 Vertex AI API："
            f"`gcloud services enable aiplatform.googleapis.com{proj_hint}`，以及账号是否拥有 Vertex AI User 权限。"
        )
    if "404" in lower or "not found" in lower:
        if mode == "vertex_ai":
            return (
                f"模型在区域 '{location or 'global'}' 不可用或找不到（{msg}）。"
                "提示：Gemini 4 与最新 3.x 模型推荐把 Region 设为 `global`（或尝试 `us-central1` / `gemini-2.5-flash`）。"
            )
    if "api key not valid" in lower or "api_key_invalid" in lower:
        return "Google AI Studio API Key 无效或已过期，请在配置页更新正确的 API Key。"
    return msg


class GenAIEngine:
    """Thread-safe service wrapping google.genai.Client for both Vertex AI and AI Studio."""

    def __init__(
        self,
        get_api_key: Callable[[str], str],
        client_factory: Optional[Callable[..., Any]] = None,
    ) -> None:
        self._get_api_key = get_api_key
        self._client_factory = client_factory or Client

    def build_client(
        self,
        profile: dict[str, Any],
        api_key_override: Optional[str] = None,
        http_options: Optional[Any] = None,
    ) -> tuple[Any, dict[str, str]]:
        mode = profile.get("mode") or "vertex_ai"
        if mode == "ai_studio":
            raw_key = (
                api_key_override.strip()
                if api_key_override and api_key_override.strip()
                else self._get_api_key(str(profile.get("id") or ""))
            )
            if not raw_key:
                raw_key = (
                    os.environ.get("GEMINI_API_KEY", "").strip()
                    or os.environ.get("GOOGLE_API_KEY", "").strip()
                )
            if not raw_key:
                raise EngineConfigError(
                    "当前 Google AI Studio 配置尚未设置 API Key。请在 Vertex Studio「配置与连接」页填入你的 API Key。"
                )
            client_kwargs: dict[str, Any] = {"vertexai": False, "api_key": raw_key}
            if http_options is not None:
                client_kwargs["http_options"] = http_options
            client = self._client_factory(**client_kwargs)
            return client, {"mode": "ai_studio", "auth_info": "API Key"}

        # Vertex AI mode
        project = str(profile.get("project") or "").strip() or os.environ.get(
            "GOOGLE_CLOUD_PROJECT", ""
        ).strip()
        location = str(profile.get("location") or "global").strip() or "global"
        auth_type = str(profile.get("auth_type") or "adc").strip()

        creds = None
        detected_project = ""
        if auth_type == "service_account":
            sa_raw = str(profile.get("service_account_path") or "").strip()
            if not sa_raw:
                raise EngineConfigError("请指定 Service Account JSON 密钥文件路径。")
            sa_path = Path(sa_raw).expanduser()
            if not sa_path.is_file():
                raise EngineConfigError(f"找不到 Service Account JSON 文件：{sa_path}")
            try:
                sa_obj = json.loads(sa_path.read_text(encoding="utf-8"))
            except Exception as exc:
                raise EngineConfigError(f"Service Account JSON 解析失败：{exc}") from exc
            if not isinstance(sa_obj, dict) or sa_obj.get("type") != "service_account":
                raise EngineConfigError("该 JSON 文件不是有效的 Google Cloud Service Account 密钥。")
            detected_project = str(sa_obj.get("project_id") or "").strip()
            creds = service_account.Credentials.from_service_account_file(
                str(sa_path), scopes=[CLOUD_PLATFORM_SCOPE]
            )
            auth_info = f"Service Account ({sa_obj.get('client_email', sa_path.name)})"
        else:
            try:
                creds, default_proj = google.auth.default(scopes=[CLOUD_PLATFORM_SCOPE])
                detected_project = str(default_proj or "").strip()
            except DefaultCredentialsError as exc:
                raise EngineConfigError(
                    "未检测到本地 ADC 凭证。请在终端运行 `gcloud auth application-default login` 完成登录。"
                ) from exc
            auth_info = "Google Cloud ADC"

        resolved_project = project or detected_project
        if not resolved_project:
            raise EngineConfigError(
                "Vertex AI 模式需要填写 Google Cloud Project ID（当前配置与 ADC 中均未检测到项目 ID）。"
            )

        client_kwargs_v: dict[str, Any] = {
            "vertexai": True,
            "project": resolved_project,
            "location": location,
            "credentials": creds,
        }
        if http_options is not None:
            client_kwargs_v["http_options"] = http_options
        client = self._client_factory(**client_kwargs_v)
        return client, {
            "mode": "vertex_ai",
            "project": resolved_project,
            "location": location,
            "auth_info": auth_info,
        }

    def test_connection(
        self, profile: dict[str, Any], api_key_override: Optional[str] = None
    ) -> dict[str, Any]:
        t0 = time.monotonic()
        mode = str(profile.get("mode") or "vertex_ai")
        project = str(profile.get("project") or "")
        location = str(profile.get("location") or "global")
        try:
            client, meta = self.build_client(profile, api_key_override=api_key_override)
            sample_models: list[str] = []
            probe_model = str(profile.get("default_model") or DEFAULT_MODEL)
            if mode == "ai_studio":
                pager = client.models.list(config={"page_size": 8})
                for item in pager:
                    mid = normalize_model_id(getattr(item, "name", "") or "")
                    if mid:
                        sample_models.append(mid)
                    if len(sample_models) >= 6:
                        break
            else:
                try:
                    client.models.count_tokens(model=probe_model, contents="ping")
                except Exception:
                    if probe_model != "gemini-2.5-flash":
                        probe_model = "gemini-2.5-flash"
                        client.models.count_tokens(model=probe_model, contents="ping")
                    else:
                        raise
            latency_ms = int((time.monotonic() - t0) * 1000)
            return {
                "ok": True,
                "mode": meta["mode"],
                "project": meta.get("project", ""),
                "location": meta.get("location", ""),
                "auth_info": meta.get("auth_info", ""),
                "probe_model": probe_model if mode == "vertex_ai" else "",
                "sample_models": sample_models,
                "latency_ms": latency_ms,
                "error": None,
            }
        except Exception as exc:
            latency_ms = int((time.monotonic() - t0) * 1000)
            return {
                "ok": False,
                "mode": mode,
                "project": project,
                "location": location,
                "auth_info": "",
                "probe_model": "",
                "sample_models": [],
                "latency_ms": latency_ms,
                "error": _friendly_api_error(exc, mode, project, location),
            }

    def list_models(
        self,
        profile: Optional[dict[str, Any]] = None,
        live: bool = False,
    ) -> dict[str, Any]:
        catalog = [dict(m) for m in MODEL_CATALOG]
        live_models: list[dict[str, Any]] = []
        live_error: Optional[str] = None
        if live and profile is not None:
            try:
                client, _ = self.build_client(profile)
                pager = client.models.list(config={"page_size": 30})
                known_ids = {m["id"] for m in catalog}
                for item in pager:
                    mid = normalize_model_id(getattr(item, "name", "") or "")
                    if not mid:
                        continue
                    disp = str(getattr(item, "display_name", "") or mid)
                    live_models.append(
                        {
                            "id": mid,
                            "display_name": disp,
                            "in_catalog": mid in known_ids,
                        }
                    )
                    if len(live_models) >= 30:
                        break
            except Exception as exc:
                live_error = _friendly_api_error(
                    exc,
                    str(profile.get("mode") or "vertex_ai"),
                    str(profile.get("project") or ""),
                    str(profile.get("location") or ""),
                )
        return {
            "catalog": catalog,
            "live_models": live_models,
            "live_error": live_error,
        }

    def count_tokens(
        self,
        profile: dict[str, Any],
        prompt: str,
        model: str = "",
        system_instruction: str = "",
        file_paths: Optional[list[str]] = None,
    ) -> dict[str, Any]:
        client, meta = self.build_client(profile)
        model_id = normalize_model_id(model or profile.get("default_model") or DEFAULT_MODEL)
        contents, att_meta = build_contents(prompt=prompt, file_paths=file_paths)
        cfg = (
            types.CountTokensConfig(system_instruction=system_instruction.strip())
            if system_instruction and system_instruction.strip()
            else None
        )
        res = client.models.count_tokens(model=model_id, contents=contents, config=cfg)
        total = int(getattr(res, "total_tokens", 0) or 0)
        cached = int(getattr(res, "cached_content_token_count", 0) or 0)
        est_input_usd = estimate_cost_usd(
            model_id, input_tokens=total, output_tokens=0, cached_tokens=cached
        )
        return {
            "ok": True,
            "mode": meta["mode"],
            "model": model_id,
            "total_tokens": total,
            "cached_tokens": cached,
            "estimated_input_cost_usd": est_input_usd,
            "attachments": att_meta,
        }

    def generate(
        self,
        profile: dict[str, Any],
        prompt: str,
        *,
        model: str = "",
        history: Optional[list[dict[str, Any]]] = None,
        file_paths: Optional[list[str]] = None,
        attachments: Optional[list[dict[str, Any]]] = None,
        system_instruction: str = "",
        temperature: Optional[float] = None,
        top_p: Optional[float] = None,
        max_output_tokens: Optional[int] = None,
        thinking_level: str = "",
        include_thoughts: bool = False,
        json_mode: bool = False,
        response_schema: str = "",
        google_search: bool = False,
    ) -> dict[str, Any]:
        t0 = time.monotonic()
        client, meta = self.build_client(profile)
        model_id = normalize_model_id(model or profile.get("default_model") or DEFAULT_MODEL)
        contents, att_meta = build_contents(
            prompt=prompt,
            history=history,
            file_paths=file_paths,
            attachments=attachments,
        )
        config = build_generate_config(
            system_instruction=system_instruction,
            temperature=temperature,
            top_p=top_p,
            max_output_tokens=max_output_tokens,
            thinking_level=thinking_level,
            include_thoughts=include_thoughts,
            json_mode=json_mode,
            response_schema=response_schema,
            google_search=google_search,
        )
        try:
            response = client.models.generate_content(
                model=model_id,
                contents=contents,
                config=config,
            )
        except Exception as exc:
            raise RuntimeError(
                _friendly_api_error(
                    exc,
                    meta["mode"],
                    meta.get("project", ""),
                    meta.get("location", ""),
                )
            ) from exc

        latency_ms = int((time.monotonic() - t0) * 1000)
        text, thought = extract_text_and_thought(response)
        usage = extract_usage(response)
        sources = extract_grounding_sources(response)
        cost_usd = estimate_cost_usd(
            model_id,
            input_tokens=usage["input_tokens"],
            output_tokens=usage["output_tokens"],
            thought_tokens=usage["thought_tokens"],
            cached_tokens=usage["cached_tokens"],
        )
        return {
            "ok": True,
            "mode": meta["mode"],
            "profile_id": profile["id"],
            "profile_label": profile["label"],
            "project": meta.get("project", ""),
            "location": meta.get("location", ""),
            "model": model_id,
            "text": text,
            "thought": thought,
            "grounding_sources": sources,
            "usage": usage,
            "cost_usd": cost_usd,
            "latency_ms": latency_ms,
            "attachments": att_meta,
        }


@dataclass
class ChatStreamJob:
    job_id: str
    session_id: str
    profile_id: str
    profile_label: str
    mode: str
    model: str
    prompt: str
    attachments_meta: list[dict[str, Any]] = field(default_factory=list)
    status: str = "running"
    text: str = ""
    thought: str = ""
    grounding_sources: list[dict[str, str]] = field(default_factory=list)
    usage: dict[str, int] = field(
        default_factory=lambda: {
            "input_tokens": 0,
            "output_tokens": 0,
            "thought_tokens": 0,
            "cached_tokens": 0,
            "total_tokens": 0,
        }
    )
    cost_usd: float = 0.0
    error: Optional[str] = None
    started_at: float = field(default_factory=time.monotonic)
    finished_at: Optional[float] = None
    cancel_event: threading.Event = field(default_factory=threading.Event)

    def to_view(self) -> dict[str, Any]:
        end_t = self.finished_at or time.monotonic()
        latency_ms = int(max(0.0, end_t - self.started_at) * 1000)
        return {
            "job_id": self.job_id,
            "session_id": self.session_id,
            "profile_id": self.profile_id,
            "profile_label": self.profile_label,
            "mode": self.mode,
            "model": self.model,
            "status": self.status,
            "finished": self.status in ("done", "error", "cancelled"),
            "text": self.text,
            "thought": self.thought,
            "grounding_sources": list(self.grounding_sources),
            "usage": dict(self.usage),
            "cost_usd": self.cost_usd,
            "latency_ms": latency_ms,
            "error": self.error,
        }


class StreamingJobManager:
    """Runs streaming Playground generation in background threads for responsive UI polling."""

    def __init__(
        self,
        engine: GenAIEngine,
        on_finished: Optional[Callable[[ChatStreamJob], None]] = None,
    ) -> None:
        self._engine = engine
        self._on_finished = on_finished
        self._lock = threading.Lock()
        self._jobs: dict[str, ChatStreamJob] = {}
        self._executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="vertex-stream")

    def start_job(
        self,
        *,
        profile: dict[str, Any],
        session_id: str,
        prompt: str,
        history: Optional[list[dict[str, Any]]] = None,
        attachments: Optional[list[dict[str, Any]]] = None,
        config: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        cfg = config or {}
        model_id = normalize_model_id(
            str(cfg.get("model") or profile.get("default_model") or DEFAULT_MODEL)
        )
        client, meta = self._engine.build_client(profile)
        contents, att_meta = build_contents(
            prompt=prompt,
            history=history,
            attachments=attachments,
        )
        gen_config = build_generate_config(
            system_instruction=str(cfg.get("system_instruction") or ""),
            temperature=cfg.get("temperature"),
            top_p=cfg.get("top_p"),
            max_output_tokens=cfg.get("max_output_tokens"),
            thinking_level=str(cfg.get("thinking_level") or ""),
            include_thoughts=bool(cfg.get("include_thoughts", False)),
            json_mode=bool(cfg.get("json_mode", False)),
            response_schema=str(cfg.get("response_schema") or ""),
            google_search=bool(cfg.get("google_search", False)),
        )

        job_id = uuid.uuid4().hex[:12]
        job = ChatStreamJob(
            job_id=job_id,
            session_id=session_id,
            profile_id=str(profile["id"]),
            profile_label=str(profile["label"]),
            mode=meta["mode"],
            model=model_id,
            prompt=prompt,
            attachments_meta=att_meta,
        )
        with self._lock:
            self._evict_old_jobs_unlocked()
            self._jobs[job_id] = job

        self._executor.submit(self._run_job, job, client, meta, contents, gen_config)
        return job.to_view()

    def _evict_old_jobs_unlocked(self) -> None:
        if len(self._jobs) < MAX_STORED_JOBS:
            return
        finished = [
            jid for jid, j in self._jobs.items() if j.status in ("done", "error", "cancelled")
        ]
        for jid in finished[: max(1, len(self._jobs) - MAX_STORED_JOBS + 1)]:
            self._jobs.pop(jid, None)

    def _run_job(
        self,
        job: ChatStreamJob,
        client: Any,
        meta: dict[str, str],
        contents: list[types.Content],
        gen_config: Optional[types.GenerateContentConfig],
    ) -> None:
        try:
            stream = client.models.generate_content_stream(
                model=job.model,
                contents=contents,
                config=gen_config,
            )
            for chunk in stream:
                if job.cancel_event.is_set():
                    with self._lock:
                        job.status = "cancelled"
                    break
                chunk_text, chunk_thought = extract_text_and_thought(chunk)
                chunk_usage = extract_usage(chunk)
                chunk_sources = extract_grounding_sources(chunk)
                with self._lock:
                    if chunk_text:
                        job.text += chunk_text
                    if chunk_thought:
                        job.thought += chunk_thought
                    if any(chunk_usage.values()):
                        job.usage = chunk_usage
                        job.cost_usd = estimate_cost_usd(
                            job.model,
                            input_tokens=chunk_usage["input_tokens"],
                            output_tokens=chunk_usage["output_tokens"],
                            thought_tokens=chunk_usage["thought_tokens"],
                            cached_tokens=chunk_usage["cached_tokens"],
                        )
                    if chunk_sources:
                        existing_uris = {s["uri"] for s in job.grounding_sources}
                        for src in chunk_sources:
                            if src["uri"] not in existing_uris:
                                job.grounding_sources.append(src)
                                existing_uris.add(src["uri"])
            with self._lock:
                if job.status == "running":
                    job.status = "cancelled" if job.cancel_event.is_set() else "done"
                job.finished_at = time.monotonic()
        except Exception as exc:
            with self._lock:
                job.status = "cancelled" if job.cancel_event.is_set() else "error"
                job.error = _friendly_api_error(
                    exc,
                    meta["mode"],
                    meta.get("project", ""),
                    meta.get("location", ""),
                )
                job.finished_at = time.monotonic()
        finally:
            if self._on_finished is not None:
                try:
                    self._on_finished(job)
                except Exception:
                    pass

    def get_job_view(self, job_id: str) -> dict[str, Any]:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                raise EngineConfigError(f"找不到任务 {job_id}。")
            return job.to_view()

    def cancel_job(self, job_id: str) -> dict[str, Any]:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                raise EngineConfigError(f"找不到任务 {job_id}。")
            job.cancel_event.set()
            if job.status == "running":
                job.status = "cancelled"
                job.finished_at = time.monotonic()
            return job.to_view()
