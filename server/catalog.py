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
        "pricing_note": "仅 Paid Tier（可使用 Ultra $40 月度赠金）",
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
