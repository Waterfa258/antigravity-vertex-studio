"""Tests for GenAIEngine, StreamingJobManager, and MCP server tool handlers."""

import asyncio
import base64
import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from google.auth.exceptions import DefaultCredentialsError

import engine as engine_mod
import server as server_mod
import settings


class _FakeModelsAPI:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    def list(self, config=None):
        self.calls.append({"op": "list", "config": config})
        return [
            SimpleNamespace(name="models/gemini-4-hydrogen", display_name="Gemini 4 Hydrogen"),
            SimpleNamespace(name="models/gemini-3.8-flash", display_name="Gemini 3.8 Flash"),
        ]

    def count_tokens(self, model=None, contents=None, config=None):
        self.calls.append({"op": "count_tokens", "model": model, "contents": contents})
        return SimpleNamespace(total_tokens=42, cached_content_token_count=0)

    def generate_content(self, model=None, contents=None, config=None):
        self.calls.append(
            {"op": "generate_content", "model": model, "contents": contents, "config": config}
        )
        return SimpleNamespace(
            candidates=[
                SimpleNamespace(
                    content=SimpleNamespace(
                        parts=[
                            SimpleNamespace(text="Let me verify...", thought=True),
                            SimpleNamespace(text='{"status": "ok"}', thought=False),
                        ]
                    ),
                    grounding_metadata=SimpleNamespace(
                        grounding_chunks=[
                            SimpleNamespace(
                                web=SimpleNamespace(
                                    title="Google Cloud Vertex AI",
                                    uri="https://cloud.google.com/vertex-ai",
                                )
                            )
                        ]
                    ),
                )
            ],
            usage_metadata=SimpleNamespace(
                prompt_token_count=120,
                candidates_token_count=30,
                thoughts_token_count=45,
                cached_content_token_count=20,
                total_token_count=195,
            ),
        )

    def generate_content_stream(self, model=None, contents=None, config=None):
        self.calls.append({"op": "stream", "model": model, "contents": contents, "config": config})
        yield SimpleNamespace(
            candidates=[
                SimpleNamespace(
                    content=SimpleNamespace(
                        parts=[SimpleNamespace(text="Thinking step 1", thought=True)]
                    ),
                    grounding_metadata=None,
                )
            ],
            usage_metadata=None,
        )
        yield SimpleNamespace(
            candidates=[
                SimpleNamespace(
                    content=SimpleNamespace(
                        parts=[SimpleNamespace(text="Hello ", thought=False)]
                    ),
                    grounding_metadata=None,
                )
            ],
            usage_metadata=None,
        )
        yield SimpleNamespace(
            candidates=[
                SimpleNamespace(
                    content=SimpleNamespace(
                        parts=[SimpleNamespace(text="Vertex!", thought=False)]
                    ),
                    grounding_metadata=None,
                )
            ],
            usage_metadata=SimpleNamespace(
                prompt_token_count=50,
                candidates_token_count=10,
                thoughts_token_count=15,
                cached_content_token_count=0,
                total_token_count=75,
            ),
        )


class _FakeClient:
    def __init__(self, **kwargs) -> None:
        self.init_kwargs = kwargs
        self.models = _FakeModelsAPI()


@pytest.fixture
def isolated_server(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    settings.set_data_dir(tmp_path)
    monkeypatch.setattr(engine_mod.google.auth, "default", lambda scopes=None: ("fake-adc-creds", "adc-proj"))
    created_clients: list[_FakeClient] = []

    def fake_factory(**kwargs):
        c = _FakeClient(**kwargs)
        created_clients.append(c)
        return c

    test_engine = engine_mod.GenAIEngine(
        get_api_key=settings.get_api_key,
        client_factory=fake_factory,
    )
    test_jobs = engine_mod.StreamingJobManager(
        engine=test_engine,
        on_finished=server_mod._on_stream_job_finished,
    )
    monkeypatch.setattr(server_mod, "engine", test_engine)
    monkeypatch.setattr(server_mod, "job_manager", test_jobs)
    return created_clients, test_engine, test_jobs


def test_build_client_dual_mode_and_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings.set_data_dir(tmp_path)
    monkeypatch.setenv("GOOGLE_GENAI_USE_VERTEXAI", "true")
    captured: list[dict] = []

    def fake_factory(**kwargs):
        captured.append(kwargs)
        return _FakeClient(**kwargs)

    eng = engine_mod.GenAIEngine(get_api_key=settings.get_api_key, client_factory=fake_factory)

    # AI Studio explicitly passes vertexai=False even if ambient GOOGLE_GENAI_USE_VERTEXAI=true
    prof_studio, _ = settings.save_profile(
        {"label": "Studio", "mode": "ai_studio"},
        api_key="AIzaTestStudioKey123456",
    )
    _, meta = eng.build_client(prof_studio)
    assert meta["mode"] == "ai_studio"
    assert captured[-1]["vertexai"] is False
    assert captured[-1]["api_key"] == "AIzaTestStudioKey123456"

    # Vertex AI ADC success
    monkeypatch.setattr(
        engine_mod.google.auth, "default", lambda scopes=None: ("adc-creds", "detected-proj")
    )
    prof_v = {
        "id": "v1",
        "mode": "vertex_ai",
        "project": "",
        "location": "global",
        "auth_type": "adc",
    }
    _, meta_v = eng.build_client(prof_v)
    assert meta_v["project"] == "detected-proj"
    assert captured[-1]["vertexai"] is True
    assert captured[-1]["location"] == "global"

    # Vertex AI ADC missing raises friendly EngineConfigError
    def _raise_adc(scopes=None):
        raise DefaultCredentialsError("no adc")

    monkeypatch.setattr(engine_mod.google.auth, "default", _raise_adc)
    with pytest.raises(engine_mod.EngineConfigError, match="gcloud auth application-default login"):
        eng.build_client(prof_v)

    # Service account validation
    sa_file = tmp_path / "sa.json"
    sa_file.write_text(
        json.dumps({"type": "service_account", "project_id": "sa-proj", "client_email": "bot@sa.iam.gserviceaccount.com"}),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        engine_mod.service_account.Credentials,
        "from_service_account_file",
        lambda path, scopes=None: "sa-creds",
    )
    prof_sa = {
        "id": "v2",
        "mode": "vertex_ai",
        "project": "",
        "location": "us-central1",
        "auth_type": "service_account",
        "service_account_path": str(sa_file),
    }
    _, meta_sa = eng.build_client(prof_sa)
    assert meta_sa["project"] == "sa-proj"
    assert captured[-1]["credentials"] == "sa-creds"


def test_generate_with_attachments_schema_and_grounding(
    tmp_path: Path, isolated_server
) -> None:
    created_clients, eng, _ = isolated_server
    sample_py = tmp_path / "demo.py"
    sample_py.write_text("def hello():\n    return 42\n", encoding="utf-8")
    sample_png = tmp_path / "img.png"
    sample_png.write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")

    prof, _ = settings.save_profile(
        {"label": "V1", "mode": "vertex_ai", "project": "gcp-123", "location": "global"}
    )

    res = eng.generate(
        prof,
        "Analyze attached files",
        model="gemini-4-neon",
        file_paths=[str(sample_py), str(sample_png)],
        thinking_level="xhigh",
        include_thoughts=True,
        response_schema='{"type": "object", "properties": {"status": {"type": "string"}}}',
        google_search=True,
    )
    assert res["text"] == '{"status": "ok"}'
    assert res["thought"] == "Let me verify..."
    assert res["usage"]["total_tokens"] == 195
    assert res["cost_usd"] > 0
    assert res["grounding_sources"] == [
        {"title": "Google Cloud Vertex AI", "uri": "https://cloud.google.com/vertex-ai"}
    ]
    assert len(res["attachments"]) == 2

    last_call = created_clients[-1].models.calls[-1]
    assert last_call["model"] == "gemini-4-neon"
    cfg = last_call["config"]
    assert cfg.response_mime_type == "application/json"
    assert cfg.response_json_schema == {
        "type": "object",
        "properties": {"status": {"type": "string"}},
    }
    assert cfg.thinking_config.include_thoughts is True
    assert cfg.thinking_config.thinking_level.value == "XHIGH"
    assert len(cfg.tools) == 1


@pytest.mark.asyncio
async def test_mcp_server_tools_and_streaming_flow(isolated_server) -> None:
    secret_key = "AIzaSecretStudioKey99887766"

    # Resource check
    html = server_mod.dashboard_html()
    assert "<!DOCTYPE html>" in html
    assert len(html.encode("utf-8")) < 10 * 1024 * 1024

    # Onboarding open before any profile
    open_res = await server_mod.open_vertex_studio()
    assert not open_res.is_error
    assert open_res.structured_content["profiles"] == []
    dumped_open = open_res.model_dump(by_alias=True)
    assert "structuredContent" in dumped_open
    assert dumped_open["isError"] is False

    # Save AI Studio profile via app-only tool and verify no secret leak
    save_studio = await server_mod.app_save_profile(
        label="AI Studio Prod",
        mode="ai_studio",
        api_key=secret_key,
        default_model="gemini-4-hydrogen",
        monthly_budget_usd=40.0,
    )
    assert not save_studio.is_error
    assert secret_key not in json.dumps(save_studio.structured_content)
    assert save_studio.structured_content["active_profile"]["api_key_masked"] == "AIza••••7766"

    # Save Vertex AI profile
    save_vertex = await server_mod.app_save_profile(
        label="GCP Vertex",
        mode="vertex_ai",
        project="proj-xyz",
        location="global",
        auth_type="adc",
        set_active=True,
    )
    assert not save_vertex.is_error
    assert save_vertex.structured_content["active_profile"]["mode"] == "vertex_ai"
    assert save_vertex.structured_content["active_profile"]["monthly_budget_usd"] == 0.0

    # Model-visible tools
    status_res = await server_mod.vertex_status()
    assert "GCP Vertex" in status_res.content[0].text
    assert secret_key not in status_res.content[0].text

    list_res = await server_mod.vertex_list_models(live=True)
    assert len(list_res.structured_content["catalog"]) >= 7
    assert len(list_res.structured_content["live_models"]) == 2

    tok_res = await server_mod.vertex_count_tokens(prompt="hello")
    assert tok_res.structured_content["total_tokens"] == 42

    gen_res = await server_mod.vertex_generate(prompt="Say ok", include_thoughts=True)
    assert not gen_res.is_error
    assert '{"status": "ok"}' in gen_res.content[0].text

    # Switch profile back to AI Studio
    sw_res = await server_mod.vertex_switch_profile("AI Studio Prod")
    assert sw_res.structured_content["active_profile"]["mode"] == "ai_studio"

    # Streaming chat job start -> poll -> finished
    att_b64 = base64.b64encode(b"print('hi')\n").decode("ascii")
    start_res = await server_mod.app_chat_job(
        action="start",
        prompt="Explain this snippet",
        attachments=[{"name": "hi.py", "mime_type": "text/x-python", "data_base64": att_b64}],
    )
    job_id = start_res.structured_content["job_id"]

    final_view = None
    for _ in range(40):
        poll_res = await server_mod.app_chat_job(action="poll", job_id=job_id)
        final_view = poll_res.structured_content
        if final_view["finished"]:
            break
        await asyncio.sleep(0.02)

    assert final_view is not None
    assert final_view["status"] == "done"
    assert final_view["text"] == "Hello Vertex!"
    assert final_view["thought"] == "Thinking step 1"
    assert final_view["usage"]["total_tokens"] == 75
    assert len(final_view["snapshot"]["active_session"]["messages"]) == 2
    assert final_view["snapshot"]["usage"]["totals"]["calls"] == 2

    # Also test cancel_job and session/usage management tools
    cancel_res = await server_mod.app_chat_job(action="cancel", job_id=job_id)
    assert not cancel_res.is_error
    sess_res = await server_mod.app_manage_session(action="create", title="Chat 2")
    assert len(sess_res.structured_content["sessions"]) >= 2
    clear_u_res = await server_mod.app_clear_usage()
    assert clear_u_res.structured_content["usage"]["totals"]["calls"] == 0
