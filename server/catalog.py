"""Curated Gemini model catalog, pricing table, and Vertex AI region presets."""

from typing import Any, Optional

DEFAULT_MODEL = "gemini-4-hydrogen"

VERTEX_LOCATIONS: list[dict[str, str]] = [
    {"id": "global", "label": "global (推荐 — Gemini 4 / 最新预览模型首选)"},
    {"id": "us-central1", "label": "us-central1 (爱荷华)"},
    {"id": "us-east4", "label": "us-east4 (北弗吉尼亚)"},
    {"id": "us-west1", "label": "us-west1 (俄勒冈)"},
    {"id": "europe-west4", "label": "europe-west4 (荷兰)"},
    {"id": "asia-northeast1", "label": "asia-northeast1 (东京)"},
    {"id": "asia-southeast1", "label": "asia-southeast1 (新加坡)"},
]

MODEL_CATALOG: list[dict[str, Any]] = [
    {
        "id": "gemini-4-hydrogen",
        "label": "Gemini 4 Hydrogen",
        "group": "Gemini 4 系列",
        "description": "日常开发、编码与 Agent 工作流主力模型，1M 上下文，均衡高性价比。",
        "context_window": 1_000_000,
        "max_output_tokens": 65_536,
        "input_usd_per_1m": 1.50,
        "output_usd_per_1m": 7.50,
        "cached_input_usd_per_1m": 0.075,
        "thinking_levels": ["low", "medium", "high", "xhigh"],
        "default_thinking_level": "high",
        "free_tier": True,
        "pricing_note": "Standard Paid Tier（支持 Free Tier 测试）",
    },
    {
        "id": "gemini-4-neon",
        "label": "Gemini 4 Neon",
        "group": "Gemini 4 系列",
        "description": "前沿高阶推理模型，适合复杂代码重构、科学与深度知识推理。",
        "context_window": 1_000_000,
        "max_output_tokens": 65_536,
        "input_usd_per_1m": 3.00,
        "output_usd_per_1m": 15.00,
        "cached_input_usd_per_1m": 0.15,
        "thinking_levels": ["low", "medium", "high", "xhigh"],
        "default_thinking_level": "high",
        "free_tier": False,
        "pricing_note": "仅 Paid Tier（按标准付费层费率计费）",
    },
    {
        "id": "gemini-4-argon",
        "label": "Gemini 4 Argon",
        "group": "Gemini 4 系列",
        "description": "高效前沿推理模型，在复杂代码、数学与科学任务上比 Carbon 更省 Token。",
        "context_window": 1_000_000,
        "max_output_tokens": 65_536,
        "input_usd_per_1m": 4.00,
        "output_usd_per_1m": 20.00,
        "cached_input_usd_per_1m": 0.20,
        "thinking_levels": ["low", "medium", "high"],
        "default_thinking_level": "medium",
        "free_tier": False,
        "pricing_note": "仅 Paid Tier",
    },
    {
        "id": "gemini-4-carbon",
        "label": "Gemini 4 Carbon",
        "group": "Gemini 4 系列",
        "description": "最强旗舰推理模型，面向高难度软件工程、科研与超长生成。",
        "context_window": 1_000_000,
        "max_output_tokens": 65_536,
        "input_usd_per_1m": 4.00,
        "output_usd_per_1m": 20.00,
        "cached_input_usd_per_1m": 0.20,
        "thinking_levels": ["low", "medium", "high"],
        "default_thinking_level": "medium",
        "free_tier": False,
        "pricing_note": "仅 Paid Tier",
    },
    {
        "id": "gemini-3.8-flash",
        "label": "Gemini 3.8 Flash",
        "group": "Gemini 3.x Flash 系列",
        "description": "高智能 Flash 模型，长程编码与工具调用极快且便宜（推荐高频任务）。",
        "context_window": 1_000_000,
        "max_output_tokens": 65_536,
        "input_usd_per_1m": 0.75,
        "output_usd_per_1m": 3.75,
        "cached_input_usd_per_1m": 0.075,
        "thinking_levels": ["low", "medium", "high"],
        "default_thinking_level": "medium",
        "free_tier": True,
        "pricing_note": "2026-12-31 前优惠价 $0.75/$3.75（2027-01-01 起 $1.50/$7.50）",
    },
    {
        "id": "gemini-3.6-flash",
        "label": "Gemini 3.6 Flash",
        "group": "Gemini 3.x Flash 系列",
        "description": "均衡速度与多模态理解的 Flash 模型。",
        "context_window": 1_000_000,
        "max_output_tokens": 65_536,
        "input_usd_per_1m": 0.75,
        "output_usd_per_1m": 3.75,
        "cached_input_usd_per_1m": 0.075,
        "thinking_levels": ["minimal", "low", "medium", "high"],
        "default_thinking_level": "medium",
        "free_tier": True,
        "pricing_note": "2026-12-31 前优惠价 $0.75/$3.75（2027-01-01 起 $1.50/$7.50）",
    },
    {
        "id": "gemini-3.5-flash-lite",
        "label": "Gemini 3.5 Flash-Lite",
        "group": "Gemini 3.x Flash 系列",
        "description": "极低成本大吞吐模型，适合批量总结、翻译、结构化抽取与轻量分类。",
        "context_window": 1_000_000,
        "max_output_tokens": 65_536,
        "input_usd_per_1m": 0.30,
        "output_usd_per_1m": 2.50,
        "cached_input_usd_per_1m": 0.03,
        "thinking_levels": ["minimal", "low", "medium", "high"],
        "default_thinking_level": "minimal",
        "free_tier": True,
        "pricing_note": "Standard Paid Tier",
    },
    {
        "id": "gemini-3.1-pro-preview",
        "label": "Gemini 3.1 Pro (Preview)",
        "group": "Gemini 3.x 系列",
        "description": "Gemini 3.1 Pro 预览版。",
        "context_window": 1_000_000,
        "max_output_tokens": 65_536,
        "input_usd_per_1m": 2.00,
        "output_usd_per_1m": 12.00,
        "cached_input_usd_per_1m": 0.20,
        "thinking_levels": ["low", "medium", "high"],
        "default_thinking_level": "high",
        "free_tier": False,
        "pricing_note": "预览版参考价",
    },
    {
        "id": "gemini-2.5-flash",
        "label": "Gemini 2.5 Flash",
        "group": "兼容备选",
        "description": "区域兼容性极佳的经典稳定型号（Vertex AI 全区域可用）。",
        "context_window": 1_000_000,
        "max_output_tokens": 65_536,
        "input_usd_per_1m": 0.30,
        "output_usd_per_1m": 2.50,
        "cached_input_usd_per_1m": 0.03,
        "thinking_levels": ["low", "medium", "high"],
        "default_thinking_level": "medium",
        "free_tier": True,
        "pricing_note": "区域兼容参考价",
    },
]

_CATALOG_BY_ID: dict[str, dict[str, Any]] = {m["id"]: m for m in MODEL_CATALOG}


def normalize_model_id(name: str) -> str:
    """Normalize resource paths like 'models/gemini-4-hydrogen' or 'publishers/google/models/...'."""
    cleaned = (name or "").strip()
    for prefix in ("publishers/google/models/", "models/"):
        if cleaned.startswith(prefix):
            cleaned = cleaned[len(prefix) :]
    return cleaned


def get_model_info(model_id: str) -> Optional[dict[str, Any]]:
    """Return catalog metadata for a known model ID, or None if custom/unknown."""
    norm = normalize_model_id(model_id)
    if norm in _CATALOG_BY_ID:
        return dict(_CATALOG_BY_ID[norm])
    return None


def estimate_cost_usd(
    model_id: str,
    input_tokens: int = 0,
    output_tokens: int = 0,
    thought_tokens: int = 0,
    cached_tokens: int = 0,
) -> float:
    """Estimate USD cost using curated standard paid-tier rates (output includes thinking tokens)."""
    info = get_model_info(model_id)
    if info is None:
        return 0.0
    in_tok = max(0, int(input_tokens or 0))
    out_tok = max(0, int(output_tokens or 0))
    think_tok = max(0, int(thought_tokens or 0))
    cache_tok = min(in_tok, max(0, int(cached_tokens or 0)))
    uncached_in = max(0, in_tok - cache_tok)
    billable_out = out_tok + think_tok

    cost = (
        (uncached_in / 1_000_000.0) * float(info["input_usd_per_1m"])
        + (cache_tok / 1_000_000.0) * float(info["cached_input_usd_per_1m"])
        + (billable_out / 1_000_000.0) * float(info["output_usd_per_1m"])
    )
    return round(cost, 6)


# ---------------------------------------------------------------------------
# Flow-style Media Studio catalog (Image / Video / Music)
# ---------------------------------------------------------------------------

MEDIA_CATALOG: dict[str, list[dict[str, Any]]] = {
    "image": [
        {
            "id": "gemini-nano-banana-2.1",
            "label": "Nano Banana 2.1",
            "backends": ["ai_studio", "vertex_ai"],
            "description": "旗舰图像生成与多图编辑，支持参考图融合与高细节输出。",
            "aspect_ratios": ["16:9", "9:16", "1:1", "4:3", "3:4"],
            "sizes": ["1K", "2K", "4K"],
            "est_usd_by_size": {"1K": 0.067, "2K": 0.101, "4K": 0.151},
        },
        {
            "id": "gemini-3.1-flash-image",
            "label": "Nano Banana 2",
            "backends": ["ai_studio", "vertex_ai"],
            "description": "高速高质量生图与编辑，分镜与角色素材生成主力。",
            "aspect_ratios": ["16:9", "9:16", "1:1", "4:3", "3:4"],
            "sizes": ["512px", "1K", "2K", "4K"],
            "est_usd_by_size": {"512px": 0.045, "1K": 0.067, "2K": 0.101, "4K": 0.151},
        },
        {
            "id": "gemini-3.1-flash-lite-image",
            "label": "Nano Banana 2 Lite",
            "backends": ["ai_studio", "vertex_ai"],
            "description": "极速轻量生图模型，适合快速草图与大量灵感试错。",
            "aspect_ratios": ["16:9", "9:16", "1:1", "4:3", "3:4"],
            "sizes": ["512px", "1K", "2K"],
            "est_usd_by_size": {"512px": 0.02, "1K": 0.03, "2K": 0.05},
        },
        {
            "id": "gemini-3-pro-image",
            "label": "Nano Banana Pro",
            "backends": ["ai_studio", "vertex_ai"],
            "description": "专业摄影棚级细节与精准文字排版渲染。",
            "aspect_ratios": ["16:9", "9:16", "1:1", "4:3", "3:4"],
            "sizes": ["1K", "2K", "4K"],
            "est_usd_by_size": {"1K": 0.12, "2K": 0.18, "4K": 0.24},
        },
    ],
    "video": [
        {
            "id": "gemini-omni-1.2-flash",
            "label": "Gemini Omni 1.2 Flash",
            "backends": ["ai_studio"],
            "description": "支持 3–15s 视频生成与编辑、首尾帧转场、多图参考及最长 30s 续写（含原生音频）。",
            "aspect_ratios": ["16:9", "9:16"],
            "resolutions": ["360p", "720p", "1080p", "4k"],
            "min_duration": 3,
            "max_duration": 15,
            "default_duration": 8,
            "supports_audio_toggle": False,
            "est_usd_per_sec": {"360p": 0.023, "720p": 0.07, "1080p": 0.104, "4k": 0.209},
        },
        {
            "id": "veo-3.1-generate-001",
            "label": "Veo 3.1 (Vertex AI)",
            "backends": ["vertex_ai"],
            "description": "Vertex AI 旗舰电影级视频生成，支持首尾帧、参考图 Ingredients 与原生配音。",
            "aspect_ratios": ["16:9", "9:16"],
            "resolutions": ["720p", "1080p"],
            "min_duration": 4,
            "max_duration": 8,
            "default_duration": 6,
            "supports_audio_toggle": True,
            "est_usd_per_sec_silent": 0.20,
            "est_usd_per_sec_audio": 0.40,
        },
        {
            "id": "veo-3.1-fast-generate-001",
            "label": "Veo 3.1 Fast (Vertex AI)",
            "backends": ["vertex_ai"],
            "description": "Vertex AI 快速视频生成模型，适合分镜预演与高频迭代。",
            "aspect_ratios": ["16:9", "9:16"],
            "resolutions": ["720p", "1080p"],
            "min_duration": 4,
            "max_duration": 8,
            "default_duration": 6,
            "supports_audio_toggle": True,
            "est_usd_per_sec_silent": 0.10,
            "est_usd_per_sec_audio": 0.15,
        },
    ],
    "music": [
        {
            "id": "lyria-3.5",
            "label": "Lyria 3.5",
            "backends": ["ai_studio", "vertex_ai"],
            "description": "旗舰全曲音乐生成（含歌词与完整编曲结构），支持文生音乐与最多 10 张参考图配乐。",
            "est_usd_per_request": 0.08,
        },
        {
            "id": "lyria-3-clip-preview",
            "label": "Lyria 3 Clip (30s)",
            "backends": ["ai_studio", "vertex_ai"],
            "description": "30 秒短配乐与循环背景音轨预览，适合配合视频片段快速配乐。",
            "est_usd_per_request": 0.03,
        },
    ],
}

_MEDIA_BY_ID: dict[str, dict[str, Any]] = {
    item["id"]: {**item, "kind": kind}
    for kind, items in MEDIA_CATALOG.items()
    for item in items
}


def get_media_model_info(model_id: str) -> Optional[dict[str, Any]]:
    norm = normalize_model_id(model_id)
    if norm in _MEDIA_BY_ID:
        return dict(_MEDIA_BY_ID[norm])
    return None


def estimate_media_cost_usd(
    kind: str,
    model_id: str,
    *,
    duration_sec: int = 8,
    resolution: str = "720p",
    image_size: str = "1K",
    count: int = 1,
    generate_audio: bool = True,
) -> float:
    """Estimate USD cost for Image, Video, or Music generation."""
    norm = normalize_model_id(model_id)
    info = _MEDIA_BY_ID.get(norm)
    n = max(1, int(count or 1))
    k = (kind or "").strip().lower()

    if k == "image":
        if info and isinstance(info.get("est_usd_by_size"), dict):
            unit = float(info["est_usd_by_size"].get(image_size, info["est_usd_by_size"].get("1K", 0.067)))
        else:
            unit = 0.067
        return round(unit * n, 6)

    if k == "video":
        sec = max(1, int(duration_sec or 8))
        res_key = (resolution or "720p").strip().lower()
        if info:
            if isinstance(info.get("est_usd_per_sec"), dict):
                rate = float(info["est_usd_per_sec"].get(res_key, 0.07))
                return round(rate * sec * n, 6)
            rate = float(
                info.get("est_usd_per_sec_audio", 0.40)
                if generate_audio
                else info.get("est_usd_per_sec_silent", 0.20)
            )
            return round(rate * sec * n, 6)
        return round(0.07 * sec * n, 6)

    if k == "music":
        unit = float(info.get("est_usd_per_request", 0.08)) if info else 0.08
        return round(unit * n, 6)

    return 0.0
