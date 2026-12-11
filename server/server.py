"""Vertex Studio MCP Server — dual-mode Vertex AI & Google AI Studio workbench for Antigravity."""

import argparse
import asyncio
import base64
import json
import logging
import os
from pathlib import Path
import sys
from typing import Any, Literal, Optional

from mcp import types
from mcp.server.mcpserver import MCPServer

SERVER_DIR = Path(__file__).resolve().parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

from catalog import DEFAULT_MODEL, MEDIA_CATALOG, MODEL_CATALOG, VERTEX_LOCATIONS  # noqa: E402
from engine import ChatStreamJob, GenAIEngine, StreamingJobManager  # noqa: E402
from media_engine import MediaEngine, MediaJob, MediaJobManager  # noqa: E402
from settings import (  # noqa: E402
    PLUGIN_ROOT,
    append_media_item,
    append_session_messages,
    append_usage_record,
    clear_session,
    clear_usage_records,
    create_session,
    delete_media_item,
    delete_profile,
    delete_session,
    detect_local_env_hints,
    get_active_session,
    get_api_key,
    get_masked_profiles,
    get_media_item,
    get_media_output_dir,
    list_media_items,
    list_sessions_summary,
    load_settings,
    resolve_profile,
    save_profile,
    select_session,
    set_data_dir,
    set_media_output_dir,
    summarize_usage,
    switch_active_profile,
    update_session_config,
)

logging.basicConfig(
    level=logging.INFO,
    stream=sys.stderr,
    format="%(asctime)s [vertex-studio] %(levelname)s %(message)s",
)
logger = logging.getLogger("vertex-studio")

APP_URI = "ui://vertex-studio/dashboard.html"
DEFAULT_HTML_PATH = PLUGIN_ROOT / "ui" / "dist" / "dashboard.html"

mcp = MCPServer("vertex-studio")

PANE_META = {
    "ui": {"resourceUri": APP_URI},
    "com.google.antigravity/ui": {
        "entrypoints": [
            {"type": "aux_pane", "title": "Vertex Studio"},
            {"type": "global", "title": "Vertex Studio"},
        ]
    },
}

MODEL_AND_APP_META = {"ui": {"visibility": ["model", "app"]}}
APP_ONLY_META = {"ui": {"visibility": ["app"]}}

engine = GenAIEngine(get_api_key=get_api_key)


def _on_stream_job_finished(job: ChatStreamJob) -> None:
    """Persist completed Playground turn & usage record."""
    if job.status in ("done", "cancelled") and (job.text.strip() or job.thought.strip()):
        new_msgs = [
            {
                "role": "user",
                "text": job.prompt,
                "attachments": job.attachments_meta,
            },
            {
                "role": "model",
                "text": job.text,
                "thought": job.thought,
                "grounding_sources": job.grounding_sources,
                "model": job.model,
                "profile_id": job.profile_id,
                "profile_label": job.profile_label,
                "mode": job.mode,
                "usage": job.usage,
                "cost_usd": job.cost_usd,
                "latency_ms": job.to_view()["latency_ms"],
                "cancelled": job.status == "cancelled",
            },
        ]
        append_session_messages(job.session_id, new_msgs, auto_title=job.prompt)

    if any(job.usage.values()) or job.status == "done":
        append_usage_record(
            {
                "profile_id": job.profile_id,
                "profile_label": job.profile_label,
                "mode": job.mode,
                "model": job.model,
                "source": "playground",
                "input_tokens": job.usage.get("input_tokens", 0),
                "output_tokens": job.usage.get("output_tokens", 0),
                "thought_tokens": job.usage.get("thought_tokens", 0),
                "cached_tokens": job.usage.get("cached_tokens", 0),
                "total_tokens": job.usage.get("total_tokens", 0),
                "estimated_cost_usd": job.cost_usd,
                "latency_ms": job.to_view()["latency_ms"],
                "ok": job.status == "done",
                "prompt_preview": job.prompt,
            }
        )


job_manager = StreamingJobManager(engine=engine, on_finished=_on_stream_job_finished)
media_engine = MediaEngine(genai_engine=engine, output_dir_fn=get_media_output_dir)


def _on_media_job_finished(job: MediaJob) -> None:
    """Persist completed Media Studio outputs & usage record."""
    if not job.items or job.cancel_event.is_set():
        return
    saved: list[dict[str, Any]] = []
    for item in job.items:
        saved.append(append_media_item(item))
    job.items = saved
    append_usage_record(
        {
            "profile_id": job.profile_id,
            "profile_label": job.profile_label,
            "mode": job.mode,
            "model": job.model,
            "source": "media_studio",
            "input_tokens": 0,
            "output_tokens": 0,
            "thought_tokens": 0,
            "cached_tokens": 0,
            "total_tokens": 0,
            "estimated_cost_usd": job.cost_usd,
            "latency_ms": job.to_view()["latency_ms"],
            "ok": True,
            "prompt_preview": f"[{job.kind}] {job.prompt}",
        }
    )


media_job_manager = MediaJobManager(
    media_engine=media_engine, on_finished=_on_media_job_finished
)


def _collect_snapshot(
    notice: Optional[str] = None,
    test_result: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    settings = load_settings()
    profiles = get_masked_profiles(settings)
    active_profile = next((p for p in profiles if p["is_active"]), None)
    active_session = get_active_session()
    active_session_id, sessions_summary = list_sessions_summary()
    usage_summary = summarize_usage(settings)
    env_hints = detect_local_env_hints()

    return {
        "active_profile_id": settings.get("active_profile_id"),
        "active_profile": active_profile,
        "profiles": profiles,
        "active_session_id": active_session_id,
        "active_session": active_session,
        "sessions": sessions_summary,
        "usage": usage_summary,
        "media_output_dir": str(get_media_output_dir()),
        "media_items": list_media_items()[:60],
        "catalog": {
            "default_model": DEFAULT_MODEL,
            "models": MODEL_CATALOG,
            "vertex_locations": VERTEX_LOCATIONS,
            "media": MEDIA_CATALOG,
        },
        "env_hints": env_hints,
        "notice": notice,
        "last_test": test_result,
    }


def _format_status_summary(snap: dict[str, Any]) -> str:
    profiles = snap.get("profiles") or []
    active = snap.get("active_profile")
    usage = snap.get("usage") or {}
    totals = usage.get("totals") or {}
    lines = ["Vertex Studio 状态概览："]
    if active:
        mode_name = "Vertex AI (GCP)" if active["mode"] == "vertex_ai" else "Google AI Studio"
        extra = (
            f"project={active['project'] or '(ADC 默认)'}, location={active['location']}, auth={active['auth_type']}"
            if active["mode"] == "vertex_ai"
            else f"key={active['api_key_masked'] or '未填写'}"
        )
        lines.append(
            f"- 当前激活配置：{active['label']} [{mode_name}] ({extra}), 默认模型={active['default_model']}"
        )
    else:
        lines.append("- 当前尚未配置任何连接，请在 Vertex Studio 面板中新增 Vertex AI 或 AI Studio 配置。")

    lines.append(
        f"- 本月（{usage.get('month', '')}）调用 {totals.get('calls', 0)} 次，"
        f"总 Token {totals.get('total_tokens', 0):,}，估算费用 ${totals.get('estimated_cost_usd', 0.0):.4f}"
    )
    if profiles:
        lines.append(f"- 已保存配置数：{len(profiles)}")
    return "\n".join(lines)


def _ok_result(
    text: str,
    structured: dict[str, Any],
) -> types.CallToolResult:
    return types.CallToolResult(
        content=[types.TextContent(type="text", text=text)],
        structuredContent=structured,
    )


def _error_result(message: str, structured: Optional[dict[str, Any]] = None) -> types.CallToolResult:
    payload = structured if structured is not None else {"ok": False, "error": message}
    return types.CallToolResult(
        content=[types.TextContent(type="text", text=message)],
        structuredContent=payload,
        isError=True,
    )


@mcp.resource(
    APP_URI,
    name="Vertex Studio Dashboard",
    mime_type="text/html;profile=mcp-app",
    meta={"ui": {"prefersBorder": False}},
)
def dashboard_html() -> str:
    html_path = Path(os.environ.get("VERTEX_STUDIO_APP_HTML", str(DEFAULT_HTML_PATH)))
    if not html_path.exists():
        return "<html><body><p>Vertex Studio UI bundle not found. Run npm run build in ui/.</p></body></html>"
    return html_path.read_text(encoding="utf-8")


@mcp.tool(
    name="open_vertex_studio",
    title="Vertex Studio",
    description="Open the interactive Vertex Studio workbench (Playground, Vertex AI & AI Studio profile settings, and token/USD usage monitor).",
    meta=PANE_META,
)
async def open_vertex_studio() -> types.CallToolResult:
    snap = await asyncio.to_thread(_collect_snapshot)
    return _ok_result(_format_status_summary(snap), snap)


@mcp.tool(
    name="vertex_status",
    title="Get Vertex Studio Status",
    description="Inspect active and saved Vertex AI / Google AI Studio profiles (secrets masked), local ADC/env detection hints, and current-month token & USD spend summary.",
    meta=MODEL_AND_APP_META,
)
async def vertex_status() -> types.CallToolResult:
    snap = await asyncio.to_thread(_collect_snapshot)
    summary = {
        "active_profile_id": snap["active_profile_id"],
        "active_profile": snap["active_profile"],
        "profiles": snap["profiles"],
        "usage": snap["usage"],
        "env_hints": snap["env_hints"],
    }
    return _ok_result(_format_status_summary(snap), summary)


@mcp.tool(
    name="vertex_list_models",
    title="List Gemini Models",
    description="List curated Gemini models with pricing and thinking levels. Set live=True to also query live models from the active Vertex AI or Google AI Studio endpoint.",
    meta=MODEL_AND_APP_META,
)
async def vertex_list_models(
    profile: str = "",
    live: bool = False,
) -> types.CallToolResult:
    resolved = await asyncio.to_thread(resolve_profile, profile)
    if live and resolved is None:
        return _error_result("尚未配置任何连接，无法在线拉取模型列表；请先在 Vertex Studio 面板添加配置。")
    res = await asyncio.to_thread(engine.list_models, resolved, live)
    lines = [f"内置推荐模型共 {len(res['catalog'])} 个（默认 {DEFAULT_MODEL}）："]
    for m in res["catalog"]:
        lines.append(
            f"- {m['id']} ({m['label']}): 输入 ${m['input_usd_per_1m']}/1M, 输出 ${m['output_usd_per_1m']}/1M"
        )
    if live:
        if res.get("live_error"):
            lines.append(f"\n在线拉取失败：{res['live_error']}")
        else:
            lines.append(f"\n在线拉取到 {len(res['live_models'])} 个可用模型。")
    return _ok_result("\n".join(lines), res)


@mcp.tool(
    name="vertex_generate",
    title="Generate with Vertex AI / AI Studio",
    description="Run a Gemini prompt (optionally analyzing local files via file_paths, structured JSON output, thinking_level, or Google Search grounding) using your active or specified Vertex AI / AI Studio profile, and record token & USD usage.",
    meta=MODEL_AND_APP_META,
)
async def vertex_generate(
    prompt: str,
    model: str = "",
    system_instruction: str = "",
    file_paths: Optional[list[str]] = None,
    profile: str = "",
    temperature: Optional[float] = None,
    top_p: Optional[float] = None,
    max_output_tokens: Optional[int] = None,
    thinking_level: str = "",
    include_thoughts: bool = False,
    json_mode: bool = False,
    response_schema: str = "",
    google_search: bool = False,
) -> types.CallToolResult:
    resolved = await asyncio.to_thread(resolve_profile, profile)
    if resolved is None:
        return _error_result(
            "尚未配置任何 Vertex AI 或 Google AI Studio 连接。请先打开 Vertex Studio 面板新增配置。"
        )
    try:
        res = await asyncio.to_thread(
            engine.generate,
            resolved,
            prompt,
            model=model,
            file_paths=file_paths,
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
    except Exception as exc:
        return _error_result(f"调用失败：{exc}")

    usage = res["usage"]
    await asyncio.to_thread(
        append_usage_record,
        {
            "profile_id": res["profile_id"],
            "profile_label": res["profile_label"],
            "mode": res["mode"],
            "model": res["model"],
            "source": "agent",
            "input_tokens": usage["input_tokens"],
            "output_tokens": usage["output_tokens"],
            "thought_tokens": usage["thought_tokens"],
            "cached_tokens": usage["cached_tokens"],
            "total_tokens": usage["total_tokens"],
            "estimated_cost_usd": res["cost_usd"],
            "latency_ms": res["latency_ms"],
            "ok": True,
            "prompt_preview": prompt,
        },
    )

    header = (
        f"[{res['profile_label']} · {res['mode']} · {res['model']}] "
        f"tokens={usage['total_tokens']:,} (in={usage['input_tokens']:,}, out={usage['output_tokens']:,}"
        + (f", thought={usage['thought_tokens']:,}" if usage["thought_tokens"] else "")
        + f") · est=${res['cost_usd']:.5f} · {res['latency_ms']}ms"
    )
    parts = [header, "", res["text"]]
    if include_thoughts and res.get("thought"):
        parts.extend(["", "---", "**Thinking Summary**", res["thought"]])
    if res.get("grounding_sources"):
        parts.extend(["", "**Grounding Sources**"])
        for src in res["grounding_sources"]:
            parts.append(f"- {src['title']}: {src['uri']}")
    return _ok_result("\n".join(parts), res)


@mcp.tool(
    name="vertex_count_tokens",
    title="Count Gemini Input Tokens",
    description="Count input tokens and estimate input cost (USD) for a prompt and optional local file_paths on the active or specified profile.",
    meta=MODEL_AND_APP_META,
)
async def vertex_count_tokens(
    prompt: str,
    model: str = "",
    system_instruction: str = "",
    file_paths: Optional[list[str]] = None,
    profile: str = "",
) -> types.CallToolResult:
    resolved = await asyncio.to_thread(resolve_profile, profile)
    if resolved is None:
        return _error_result("尚未配置任何连接，请先打开 Vertex Studio 面板新增配置。")
    try:
        res = await asyncio.to_thread(
            engine.count_tokens,
            resolved,
            prompt,
            model=model,
            system_instruction=system_instruction,
            file_paths=file_paths,
        )
    except Exception as exc:
        return _error_result(f"Token 计算失败：{exc}")
    summary = (
        f"[{res['model']} · {res['mode']}] 输入 Token={res['total_tokens']:,}，"
        f"预估输入费用=${res['estimated_input_cost_usd']:.6f}"
    )
    return _ok_result(summary, res)


@mcp.tool(
    name="vertex_switch_profile",
    title="Switch Vertex Studio Profile",
    description="Switch the active default Vertex AI or Google AI Studio profile by ID or label.",
    meta=MODEL_AND_APP_META,
)
async def vertex_switch_profile(profile: str) -> types.CallToolResult:
    matched, _ = await asyncio.to_thread(switch_active_profile, profile)
    if matched is None:
        return _error_result(f"找不到匹配的配置：{profile}")
    snap = await asyncio.to_thread(
        _collect_snapshot, notice=f"已切换到配置「{matched['label']}」（{matched['mode']}）"
    )
    return _ok_result(
        f"已切换当前默认配置为「{matched['label']}」({matched['mode']})",
        snap,
    )


def _record_agent_media(res: dict[str, Any], prompt: str) -> list[dict[str, Any]]:
    saved = [append_media_item(it) for it in res.get("items") or []]
    res["items"] = saved
    append_usage_record(
        {
            "profile_id": res["profile_id"],
            "profile_label": res["profile_label"],
            "mode": res["mode"],
            "model": res["model"],
            "source": "agent",
            "input_tokens": 0,
            "output_tokens": 0,
            "thought_tokens": 0,
            "cached_tokens": 0,
            "total_tokens": 0,
            "estimated_cost_usd": res.get("cost_usd", 0.0),
            "latency_ms": res.get("latency_ms", 0),
            "ok": True,
            "prompt_preview": f"[{res['kind']}] {prompt}",
        }
    )
    return saved


@mcp.tool(
    name="vertex_generate_image",
    title="Generate Image with Nano Banana",
    description="Generate or edit an image using Nano Banana models (gemini-nano-banana-2.1, gemini-3.1-flash-image, gemini-3.1-flash-lite-image, gemini-3-pro-image) on Vertex AI or AI Studio, saving locally and returning the saved file path.",
    meta=MODEL_AND_APP_META,
)
async def vertex_generate_image(
    prompt: str,
    model: str = "",
    aspect_ratio: str = "16:9",
    image_size: str = "1K",
    reference_images: Optional[list[str]] = None,
    output_path: str = "",
    profile: str = "",
) -> types.CallToolResult:
    resolved = await asyncio.to_thread(resolve_profile, profile)
    if resolved is None:
        return _error_result("尚未配置任何连接，请先打开 Vertex Studio 面板新增配置。")
    try:
        res = await asyncio.to_thread(
            media_engine.generate_image,
            resolved,
            prompt,
            model=model,
            aspect_ratio=aspect_ratio,
            image_size=image_size,
            reference_images=reference_images,
            output_path=output_path,
        )
        saved = await asyncio.to_thread(_record_agent_media, res, prompt)
    except Exception as exc:
        return _error_result(f"生图失败：{exc}")

    lines = [
        f"[{res['profile_label']} · {res['mode']} · {res['model']}] 已生成 {len(saved)} 张图像 · est=${res['cost_usd']:.4f} · {res['latency_ms']}ms"
    ]
    for it in saved:
        lines.append(f"- {it['file_path']} ({it['aspect_ratio']}, {it['resolution']}, {it['size_bytes']:,} bytes)")
    if res.get("text"):
        lines.extend(["", res["text"]])
    return _ok_result("\n".join(lines), res)


@mcp.tool(
    name="vertex_generate_video",
    title="Generate Video with Omni / Veo",
    description="Generate or extend a video with Gemini Omni 1.2 Flash (AI Studio) or Veo 3.1 (Vertex AI). Supports first_frame, last_frame transitions, reference_images, extend_video, and previous_interaction_id.",
    meta=MODEL_AND_APP_META,
)
async def vertex_generate_video(
    prompt: str,
    model: str = "",
    aspect_ratio: str = "16:9",
    resolution: str = "720p",
    duration_sec: int = 8,
    first_frame: str = "",
    last_frame: str = "",
    reference_images: Optional[list[str]] = None,
    extend_video: str = "",
    previous_interaction_id: str = "",
    generate_audio: bool = True,
    output_path: str = "",
    profile: str = "",
) -> types.CallToolResult:
    resolved = await asyncio.to_thread(resolve_profile, profile)
    if resolved is None:
        return _error_result("尚未配置任何连接，请先打开 Vertex Studio 面板新增配置。")
    try:
        res = await asyncio.to_thread(
            media_engine.generate_video,
            resolved,
            prompt,
            model=model,
            aspect_ratio=aspect_ratio,
            resolution=resolution,
            duration_sec=duration_sec,
            first_frame=first_frame or None,
            last_frame=last_frame or None,
            reference_images=reference_images,
            extend_video=extend_video or None,
            previous_interaction_id=previous_interaction_id,
            generate_audio=generate_audio,
            output_path=output_path,
        )
        saved = await asyncio.to_thread(_record_agent_media, res, prompt)
    except Exception as exc:
        return _error_result(f"视频生成失败：{exc}")

    it = saved[0]
    lines = [
        f"[{res['profile_label']} · {res['mode']} · {res['model']}] 视频生成完成 · {it['resolution']} · {it['duration_sec']}s · est=${res['cost_usd']:.4f} · {res['latency_ms']}ms",
        f"- 文件路径: {it['file_path']} ({it['size_bytes']:,} bytes)",
    ]
    if it.get("interaction_id"):
        lines.append(f"- interaction_id: {it['interaction_id']} (可用于续写)")
    return _ok_result("\n".join(lines), res)


@mcp.tool(
    name="vertex_generate_music",
    title="Generate Music with Lyria",
    description="Generate full songs or 30s clips (with optional lyrics and up to 10 reference images) using Lyria 3.5 or Lyria 3 Clip.",
    meta=MODEL_AND_APP_META,
)
async def vertex_generate_music(
    prompt: str,
    model: str = "lyria-3.5",
    reference_images: Optional[list[str]] = None,
    output_path: str = "",
    profile: str = "",
) -> types.CallToolResult:
    resolved = await asyncio.to_thread(resolve_profile, profile)
    if resolved is None:
        return _error_result("尚未配置任何连接，请先打开 Vertex Studio 面板新增配置。")
    try:
        res = await asyncio.to_thread(
            media_engine.generate_music,
            resolved,
            prompt,
            model=model,
            reference_images=reference_images,
            output_path=output_path,
        )
        saved = await asyncio.to_thread(_record_agent_media, res, prompt)
    except Exception as exc:
        return _error_result(f"音乐生成失败：{exc}")

    it = saved[0]
    lines = [
        f"[{res['profile_label']} · {res['mode']} · {res['model']}] 音乐生成完成 · est=${res['cost_usd']:.4f} · {res['latency_ms']}ms",
        f"- 音频路径: {it['file_path']} ({it['size_bytes']:,} bytes)",
    ]
    if it.get("lyrics"):
        lines.extend(["", "**歌词 / 结构说明**", it["lyrics"][:1200]])
    return _ok_result("\n".join(lines), res)


# ---------------------------------------------------------------------------
# App-only tools (hidden from the model; keep secrets out of chat trajectory)
# ---------------------------------------------------------------------------


@mcp.tool(
    name="app_get_snapshot",
    title="Get Dashboard Snapshot",
    description="App-only tool returning full Vertex Studio dashboard state.",
    meta=APP_ONLY_META,
)
async def app_get_snapshot() -> types.CallToolResult:
    snap = await asyncio.to_thread(_collect_snapshot)
    return _ok_result("Snapshot ready", snap)


@mcp.tool(
    name="app_save_profile",
    title="Save Vertex / AI Studio Profile",
    description="App-only tool for creating or updating a Vertex AI or Google AI Studio profile (stores API keys in 0600 secrets.json).",
    meta=APP_ONLY_META,
)
async def app_save_profile(
    label: str,
    mode: Literal["vertex_ai", "ai_studio"],
    profile_id: str = "",
    project: str = "",
    location: str = "global",
    auth_type: Literal["adc", "service_account"] = "adc",
    service_account_path: str = "",
    api_key: str = "",
    default_model: str = DEFAULT_MODEL,
    monthly_budget_usd: Optional[float] = None,
    set_active: bool = True,
) -> types.CallToolResult:
    payload = {
        "id": profile_id,
        "label": label,
        "mode": mode,
        "project": project,
        "location": location,
        "auth_type": auth_type,
        "service_account_path": service_account_path,
        "default_model": default_model,
        "monthly_budget_usd": monthly_budget_usd,
    }
    try:
        saved_prof, _ = await asyncio.to_thread(
            save_profile,
            payload,
            api_key=api_key if api_key.strip() else None,
            set_active=set_active,
        )
        # Keep active session default model synced if user creates first profile
        active_sess = await asyncio.to_thread(get_active_session)
        if not active_sess.get("messages") and set_active:
            await asyncio.to_thread(
                update_session_config,
                {"model": saved_prof["default_model"]},
                active_sess["id"],
            )
        snap = await asyncio.to_thread(
            _collect_snapshot,
            notice=f"已保存配置「{saved_prof['label']}」",
        )
        return _ok_result(f"Saved profile {saved_prof['id']}", snap)
    except Exception as exc:
        return _error_result(f"保存配置失败：{exc}")


@mcp.tool(
    name="app_delete_profile",
    title="Delete Profile",
    description="App-only tool for removing a saved profile and its stored secret.",
    meta=APP_ONLY_META,
)
async def app_delete_profile(profile_id: str) -> types.CallToolResult:
    await asyncio.to_thread(delete_profile, profile_id)
    snap = await asyncio.to_thread(_collect_snapshot, notice="已删除配置")
    return _ok_result("Deleted profile", snap)


@mcp.tool(
    name="app_test_profile",
    title="Test Profile Connection",
    description="App-only tool to verify connectivity for a saved profile or unsaved form draft.",
    meta=APP_ONLY_META,
)
async def app_test_profile(
    profile_id: str = "",
    mode: str = "",
    project: str = "",
    location: str = "global",
    auth_type: str = "adc",
    service_account_path: str = "",
    api_key: str = "",
    default_model: str = DEFAULT_MODEL,
) -> types.CallToolResult:
    if profile_id and not mode:
        target = await asyncio.to_thread(resolve_profile, profile_id)
        if target is None:
            return _error_result(f"找不到配置：{profile_id}")
    else:
        resolved_mode = mode if mode in ("vertex_ai", "ai_studio") else "vertex_ai"
        existing = (
            await asyncio.to_thread(resolve_profile, profile_id) if profile_id else None
        )
        target = {
            "id": profile_id or (existing["id"] if existing else ""),
            "label": (existing["label"] if existing else "测试配置"),
            "mode": resolved_mode,
            "project": project,
            "location": location or "global",
            "auth_type": auth_type if auth_type in ("adc", "service_account") else "adc",
            "service_account_path": service_account_path,
            "default_model": default_model or DEFAULT_MODEL,
        }
    res = await asyncio.to_thread(
        engine.test_connection,
        target,
        api_key_override=api_key if api_key.strip() else None,
    )
    snap = await asyncio.to_thread(_collect_snapshot, test_result=res)
    msg = (
        f"连接成功 ({res['latency_ms']}ms)"
        if res.get("ok")
        else f"连接失败：{res.get('error', '未知错误')}"
    )
    return _ok_result(msg, snap)


@mcp.tool(
    name="app_chat_job",
    title="Manage Playground Streaming Job",
    description="App-only tool for Playground streaming execution: start, poll, cancel.",
    meta=APP_ONLY_META,
)
async def app_chat_job(
    action: Literal["start", "poll", "cancel"],
    job_id: str = "",
    prompt: str = "",
    session_id: str = "",
    profile_id: str = "",
    attachments: Optional[list[dict[str, Any]]] = None,
    config: Optional[dict[str, Any]] = None,
) -> types.CallToolResult:
    act = (action or "").strip().lower()
    if act == "start":
        resolved = await asyncio.to_thread(resolve_profile, profile_id)
        if resolved is None:
            return _error_result("请先在「配置与连接」页面添加至少一个 Vertex AI 或 Google AI Studio 配置。")
        sess = await asyncio.to_thread(get_active_session)
        sid = session_id or sess["id"]
        merged_cfg = {**(sess.get("config") or {}), **(config or {})}
        if config:
            sess = await asyncio.to_thread(update_session_config, merged_cfg, sid)
            merged_cfg = sess["config"]
        try:
            view = await asyncio.to_thread(
                job_manager.start_job,
                profile=resolved,
                session_id=sid,
                prompt=prompt,
                history=sess.get("messages") or [],
                attachments=attachments,
                config=merged_cfg,
            )
            return _ok_result(f"Started job {view['job_id']}", view)
        except Exception as exc:
            return _error_result(f"启动生成失败：{exc}")

    if act == "poll":
        try:
            view = await asyncio.to_thread(job_manager.get_job_view, job_id)
            if view.get("finished"):
                view["snapshot"] = await asyncio.to_thread(_collect_snapshot)
            return _ok_result(f"Job {job_id}: {view['status']}", view)
        except Exception as exc:
            return _error_result(f"轮询状态失败：{exc}")

    if act == "cancel":
        try:
            view = await asyncio.to_thread(job_manager.cancel_job, job_id)
            view["snapshot"] = await asyncio.to_thread(_collect_snapshot)
            return _ok_result(f"Cancelled job {job_id}", view)
        except Exception as exc:
            return _error_result(f"取消任务失败：{exc}")

    return _error_result(f"不支持的操作：{action}")


@mcp.tool(
    name="app_manage_session",
    title="Manage Playground Sessions",
    description="App-only tool for creating, selecting, clearing, deleting, or updating Playground sessions.",
    meta=APP_ONLY_META,
)
async def app_manage_session(
    action: Literal["create", "select", "clear", "delete", "update_config"],
    session_id: str = "",
    title: str = "新对话",
    config: Optional[dict[str, Any]] = None,
) -> types.CallToolResult:
    act = (action or "").strip().lower()
    active_prof = await asyncio.to_thread(resolve_profile, "")
    default_model = active_prof["default_model"] if active_prof else DEFAULT_MODEL
    if act == "create":
        await asyncio.to_thread(create_session, title=title, default_model=default_model)
    elif act == "select":
        found = await asyncio.to_thread(select_session, session_id)
        if found is None:
            return _error_result(f"找不到会话：{session_id}")
    elif act == "clear":
        await asyncio.to_thread(clear_session, session_id or None)
    elif act == "delete":
        await asyncio.to_thread(delete_session, session_id)
    elif act == "update_config":
        await asyncio.to_thread(update_session_config, config or {}, session_id or None)
    else:
        return _error_result(f"不支持的会话操作：{action}")

    snap = await asyncio.to_thread(_collect_snapshot)
    return _ok_result(f"Session action '{act}' done", snap)


@mcp.tool(
    name="app_clear_usage",
    title="Clear Usage Logs",
    description="App-only tool for clearing local usage and cost estimation records.",
    meta=APP_ONLY_META,
)
async def app_clear_usage() -> types.CallToolResult:
    await asyncio.to_thread(clear_usage_records)
    snap = await asyncio.to_thread(_collect_snapshot, notice="已清空本地用量统计记录")
    return _ok_result("Cleared usage logs", snap)


def _resolve_media_path_or_raise(media_id: str) -> dict[str, Any]:
    item = get_media_item(media_id)
    if item is None:
        raise ValueError(f"找不到媒体记录：{media_id}")
    fp = Path(str(item.get("file_path") or ""))
    if not fp.is_file():
        raise ValueError(f"媒体文件已不存在：{fp}")
    return item


@mcp.tool(
    name="app_media_job",
    title="Manage Media Studio Async Job",
    description="App-only tool for Image / Video / Music generation jobs: start, poll, cancel.",
    meta=APP_ONLY_META,
)
async def app_media_job(
    action: Literal["start", "poll", "cancel"],
    job_id: str = "",
    kind: Literal["image", "video", "music"] = "image",
    prompt: str = "",
    model: str = "",
    profile_id: str = "",
    params: Optional[dict[str, Any]] = None,
    reference_media_ids: Optional[list[str]] = None,
    first_frame_media_id: str = "",
    last_frame_media_id: str = "",
    extend_media_id: str = "",
    inline_files: Optional[list[dict[str, Any]]] = None,
) -> types.CallToolResult:
    act = (action or "").strip().lower()
    if act == "start":
        resolved = await asyncio.to_thread(resolve_profile, profile_id)
        if resolved is None:
            return _error_result("请先在「配置与连接」页面添加至少一个 Vertex AI 或 Google AI Studio 配置。")
        kw: dict[str, Any] = dict(params or {})
        try:
            refs: list[Any] = []
            for mid in reference_media_ids or []:
                if mid and mid.strip():
                    item = await asyncio.to_thread(_resolve_media_path_or_raise, mid.strip())
                    refs.append(item["file_path"])
            for inline_obj in inline_files or []:
                if isinstance(inline_obj, dict):
                    refs.append(inline_obj)
            if refs:
                kw["reference_images"] = refs

            if first_frame_media_id.strip():
                f1 = await asyncio.to_thread(
                    _resolve_media_path_or_raise, first_frame_media_id.strip()
                )
                kw["first_frame"] = f1["file_path"]
            if last_frame_media_id.strip():
                f2 = await asyncio.to_thread(
                    _resolve_media_path_or_raise, last_frame_media_id.strip()
                )
                kw["last_frame"] = f2["file_path"]
            if extend_media_id.strip():
                ext_item = await asyncio.to_thread(
                    _resolve_media_path_or_raise, extend_media_id.strip()
                )
                if (
                    ext_item.get("interaction_id")
                    and resolved.get("mode") == "ai_studio"
                    and not kw.get("previous_interaction_id")
                ):
                    kw["previous_interaction_id"] = ext_item["interaction_id"]
                else:
                    kw["extend_video"] = ext_item["file_path"]

            view = await asyncio.to_thread(
                media_job_manager.start_job,
                kind=kind,
                profile=resolved,
                prompt=prompt,
                model=model,
                kwargs=kw,
            )
            return _ok_result(f"Started media job {view['job_id']}", view)
        except Exception as exc:
            return _error_result(f"启动媒体生成失败：{exc}")

    if act == "poll":
        try:
            view = await asyncio.to_thread(media_job_manager.get_job_view, job_id)
            if view.get("finished"):
                view["snapshot"] = await asyncio.to_thread(_collect_snapshot)
            return _ok_result(f"Media job {job_id}: {view['status']}", view)
        except Exception as exc:
            return _error_result(f"轮询媒体任务失败：{exc}")

    if act == "cancel":
        try:
            view = await asyncio.to_thread(media_job_manager.cancel_job, job_id)
            view["snapshot"] = await asyncio.to_thread(_collect_snapshot)
            return _ok_result(f"Cancelled media job {job_id}", view)
        except Exception as exc:
            return _error_result(f"取消媒体任务失败：{exc}")

    return _error_result(f"不支持的媒体任务操作：{action}")


@mcp.tool(
    name="app_get_media_chunk",
    title="Read Generated Media Chunk",
    description="App-only tool that reads a base64 chunk of a generated media file tracked in media.json (stays well below 1 MiB).",
    meta=APP_ONLY_META,
)
async def app_get_media_chunk(
    media_id: str,
    offset: int = 0,
    chunk_size: int = 450_000,
) -> types.CallToolResult:
    try:
        item = await asyncio.to_thread(_resolve_media_path_or_raise, media_id)
        fp = Path(str(item["file_path"]))
        safe_offset = max(0, int(offset or 0))
        safe_size = min(600_000, max(1, int(chunk_size or 450_000)))

        def _read_chunk() -> tuple[int, bytes]:
            total = fp.stat().st_size
            with fp.open("rb") as fh:
                fh.seek(safe_offset)
                data = fh.read(safe_size)
            return total, data

        total_bytes, raw = await asyncio.to_thread(_read_chunk)
        next_offset = safe_offset + len(raw)
        done = next_offset >= total_bytes or len(raw) == 0
        payload = {
            "media_id": media_id,
            "mime_type": item.get("mime_type") or "application/octet-stream",
            "total_bytes": total_bytes,
            "offset": safe_offset,
            "next_offset": next_offset,
            "done": done,
            "chunk_base64": base64.b64encode(raw).decode("ascii"),
        }
        return _ok_result(f"Chunk {safe_offset}-{next_offset}/{total_bytes}", payload)
    except Exception as exc:
        return _error_result(f"读取媒体预览失败：{exc}")


@mcp.tool(
    name="app_delete_media",
    title="Delete Media Item",
    description="App-only tool for deleting a generated media entry (and optionally its local file).",
    meta=APP_ONLY_META,
)
async def app_delete_media(
    media_id: str,
    delete_file: bool = False,
) -> types.CallToolResult:
    ok = await asyncio.to_thread(delete_media_item, media_id, delete_file=delete_file)
    if not ok:
        return _error_result(f"找不到媒体记录：{media_id}")
    notice = "已删除记录与本地文件" if delete_file else "已移除历史记录"
    snap = await asyncio.to_thread(_collect_snapshot, notice=notice)
    return _ok_result("Deleted media item", snap)


@mcp.tool(
    name="app_set_media_dir",
    title="Set Media Output Directory",
    description="App-only tool for setting the local output directory for generated images, videos, and music.",
    meta=APP_ONLY_META,
)
async def app_set_media_dir(output_dir: str) -> types.CallToolResult:
    try:
        target = await asyncio.to_thread(set_media_output_dir, output_dir)
    except Exception as exc:
        return _error_result(f"设置输出目录失败：{exc}")
    snap = await asyncio.to_thread(
        _collect_snapshot, notice=f"已更新媒体输出目录：{target}"
    )
    return _ok_result(f"Media dir set to {target}", snap)


def main() -> None:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--data-dir", dest="data_dir", default=None)
    args, _ = parser.parse_known_args()
    data_dir = args.data_dir or os.environ.get("VERTEX_STUDIO_DATA_DIR")
    if data_dir:
        set_data_dir(data_dir)
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
