"""Tests for model catalog normalization and USD cost estimation."""

import pytest

from catalog import estimate_cost_usd, get_model_info, normalize_model_id


def test_normalize_model_id() -> None:
    assert normalize_model_id("models/gemini-4-hydrogen") == "gemini-4-hydrogen"
    assert (
        normalize_model_id("publishers/google/models/gemini-3.8-flash")
        == "gemini-3.8-flash"
    )
    assert normalize_model_id("  gemini-4-neon  ") == "gemini-4-neon"


def test_get_model_info() -> None:
    info = get_model_info("models/gemini-4-hydrogen")
    assert info is not None
    assert info["input_usd_per_1m"] == 1.50
    assert info["output_usd_per_1m"] == 7.50
    assert get_model_info("unknown-custom-model") is None


def test_estimate_cost_usd_with_cache_and_thoughts() -> None:
    # gemini-4-hydrogen: input=$1.50/1M, cached=$0.075/1M, output=$7.50/1M
    # 1M total input (500k cached + 500k uncached), 200k output + 300k thoughts = 500k billable out
    cost = estimate_cost_usd(
        "gemini-4-hydrogen",
        input_tokens=1_000_000,
        output_tokens=200_000,
        thought_tokens=300_000,
        cached_tokens=500_000,
    )
    expected = 0.5 * 1.50 + 0.5 * 0.075 + 0.5 * 7.50
    assert cost == pytest.approx(expected, rel=1e-6)

    # Unknown model returns 0.0 instead of raising
    assert estimate_cost_usd("custom-model-v1", input_tokens=1000, output_tokens=500) == 0.0

    # gemini-3.5-flash-lite: input=$0.30/1M, output=$2.50/1M
    lite_cost = estimate_cost_usd("gemini-3.5-flash-lite", input_tokens=1_000_000, output_tokens=1_000_000)
    assert lite_cost == pytest.approx(2.80, rel=1e-6)
