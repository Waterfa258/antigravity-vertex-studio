"""Tests for Flow-style Media Studio engine, async jobs, pricing, and MCP handlers."""

import asyncio
import base64
from pathlib import Path
from types import SimpleNamespace
import time

import pytest
from google.genai import types

import engine as engine_mod
import media_engine as media_mod
import server as server_mod
import settings
from catalog import estimate_media_cost_usd


class _FakeMediaClient:
    def __init__(self, **kwargs) -> None:
        self.init_kwargs = kwargs
        self.models = self._Models()
        self.files = self._Files()
        self.interactions = self._Interactions()
        self.operations = self._Operations()

    class _Models:
        def __init__(self) -> None:
            self.calls: list[dict] = []
            self.image_bytes = b"\x89PNG\r\n\x1a\nFAKEPNG"
            self.image_text = "Storyboard variation generated"
            self.veo_done_on_poll = True

        def generate_content(self, model=None, contents=None, config=None):
            self.calls.append(
                {
                    "op": "generate_content",
                    "model": model,
                    "contents": contents,
                    "config": config,
                }
            )
            return SimpleNamespace(
                candidates=[
                    SimpleNamespace(
                        content=SimpleNamespace(
                            parts=[
                                SimpleNamespace(text=self.image_text, thought=False),
                                SimpleNamespace(
                                    inline_data=SimpleNamespace(
                                        data=self.image_bytes,
                                        mime_type="image/png",
                                    ),
                                    thought=False,
                                ),
                            ]
                        )
                    )
                ]
            )

        def generate_videos(self, model=None, source=None, config=None):
            self.calls.append(
                {
                    "op": "generate_videos",
                    "model": model,
                    "source": source,
                    "config": config,
                }
            )
            return SimpleNamespace(name="operations/veo-op-1", done=False)

    class _Operations:
        def __init__(self) -> None:
            self.poll_count = 0
            self.video_bytes = b"FTYPMP4_VEO_BYTES"

        def get(self, operation):
            self.poll_count += 1
            if self.poll_count == 1:
                return SimpleNamespace(name=operation.name, done=False)
            return SimpleNamespace(
                name=operation.name,
                done=True,
                error=None,
                response=SimpleNamespace(
                    generated_videos=[
                        SimpleNamespace(
                            video=SimpleNamespace(
                                video_bytes=self.video_bytes,
                                mime_type="video/mp4",
                                uri=None,
                            )
                        )
                    ]
                ),
            )

    class _Files:
        def __init__(self) -> None:
            self.uploaded: list[str] = []
            self.get_polls = 0
            self.downloaded_bytes = b"FTYPMP4_OMNI_BYTES"

        def upload(self, file=None):
            self.uploaded.append(str(file))
            idx = len(self.uploaded)
            return SimpleNamespace(
                name=f"files/up_{idx}",
                uri=f"https://generativelanguage.googleapis.com/files/up_{idx}",
                mime_type="image/png",
                state=SimpleNamespace(name="PROCESSING"),
            )

        def get(self, name=None):
            self.get_polls += 1
            return SimpleNamespace(
                name=name,
                uri=f"https://generativelanguage.googleapis.com/{name}",
                mime_type="image/png",
                state=SimpleNamespace(name="ACTIVE"),
            )

        def download(self, file=None):
            return self.downloaded_bytes

    class _Interactions:
        def __init__(self) -> None:
            self.calls: list[dict] = []
            self.audio_bytes = b"ID3FAKELIRYA"
            self.lyrics = "[0:00 - 0:20] Neon rain over Shibuya"

        def create(self, **kwargs):
            self.calls.append(kwargs)
            model = str(kwargs.get("model") or "")
            if "omni" in model:
                return SimpleNamespace(
                    id="inter-omni-1",
                    output_video=SimpleNamespace(
                        uri="https://generativelanguage.googleapis.com/files/omni_out_1"
                    ),
                )
            return SimpleNamespace(
                id="inter-lyria-1",
                output_audio=SimpleNamespace(
                    data=base64.b64encode(self.audio_bytes).decode("ascii"),
                    mime_type="audio/mpeg",
                ),
                output_text=self.lyrics,
            )


def _setup_profiles(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    data_dir = tmp_path / "plugin_data"
    media_dir = tmp_path / "media_out"
    settings.set_data_dir(data_dir)
    settings.set_media_output_dir(str(media_dir))
    monkeypatch.setattr(
        engine_mod.google.auth, "default", lambda scopes=None: ("fake-adc", "demo-proj")
    )
    clients: list[_FakeMediaClient] = []

    def fake_factory(**kwargs):
        c = _FakeMediaClient(**kwargs)
        clients.append(c)
        return c

    eng = engine_mod.GenAIEngine(
        get_api_key=settings.get_api_key,
        client_factory=fake_factory,
    )
    m_eng = media_mod.MediaEngine(
        genai_engine=eng,
        output_dir_fn=settings.get_media_output_dir,
        poll_interval_sec=0.0,
        file_poll_interval_sec=0.0,
    )
    prof_vertex, _ = settings.save_profile(
        {
            "label": "Vertex Prod",
            "mode": "vertex_ai",
            "project": "demo-proj",
            "location": "global",
            "auth_type": "adc",
        },
        set_active=True,
    )
    prof_studio, _ = settings.save_profile(
        {"label": "AI Studio", "mode": "ai_studio"},
        api_key="AIzaFakeStudioMediaKey",
        set_active=False,
    )
    return clients, m_eng, prof_vertex, prof_studio, media_dir


def test_estimate_media_cost_usd() -> None:
    assert estimate_media_cost_usd("image", "gemini-nano-banana-2.1", image_size="1K") == pytest.approx(0.067)
    assert estimate_media_cost_usd("image", "gemini-nano-banana-2.1", image_size="2K") == pytest.approx(0.101)
    assert estimate_media_cost_usd("image", "gemini-nano-banana-2.1", image_size="4K", count=2) == pytest.approx(0.302)

    assert estimate_media_cost_usd("video", "gemini-omni-1.2-flash", duration_sec=8, resolution="720p") == pytest.approx(0.56)
    assert estimate_media_cost_usd("video", "gemini-omni-1.2-flash", duration_sec=5, resolution="1080p") == pytest.approx(0.52)
    assert estimate_media_cost_usd("video", "gemini-omni-1.2-flash", duration_sec=4, resolution="4k") == pytest.approx(0.836)

    assert estimate_media_cost_usd("video", "veo-3.1-generate-001", duration_sec=6, generate_audio=True) == pytest.approx(2.40)
    assert estimate_media_cost_usd("video", "veo-3.1-generate-001", duration_sec=6, generate_audio=False) == pytest.approx(1.20)
    assert estimate_media_cost_usd("video", "veo-3.1-fast-generate-001", duration_sec=6, generate_audio=True) == pytest.approx(0.90)
    assert estimate_media_cost_usd("video", "veo-3.1-fast-generate-001", duration_sec=6, generate_audio=False) == pytest.approx(0.60)

    assert estimate_media_cost_usd("music", "lyria-3.5") == pytest.approx(0.08)
    assert estimate_media_cost_usd("music", "lyria-3-clip-preview") == pytest.approx(0.03)


def test_media_engine_generate_image(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    clients, m_eng, prof_vertex, _, media_dir = _setup_profiles(tmp_path, monkeypatch)

    inline_ref = {
        "name": "ref.png",
        "mime_type": "image/png",
        "data_base64": base64.b64encode(b"REFIMG").decode("ascii"),
    }
    res = m_eng.generate_image(
        prof_vertex,
        "Neon cyber alley",
        model="gemini-nano-banana-2.1",
        aspect_ratio="16:9",
        image_size="2K",
        reference_images=[inline_ref],
    )

    assert res["ok"] is True
    assert res["kind"] == "image"
    assert res["cost_usd"] == pytest.approx(0.101)
    assert res["text"] == "Storyboard variation generated"
    assert len(res["items"]) == 1

    item = res["items"][0]
    saved = Path(item["file_path"])
    assert saved.parent == media_dir.resolve()
    assert saved.read_bytes() == b"\x89PNG\r\n\x1a\nFAKEPNG"
    assert item["aspect_ratio"] == "16:9"
    assert item["resolution"] == "2K"

    call = clients[-1].models.calls[0]
    assert call["config"].image_config.aspect_ratio == "16:9"
    assert call["config"].image_config.image_size == "2K"


def test_media_engine_generate_video_omni(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clients, m_eng, prof_vertex, prof_studio, _ = _setup_profiles(tmp_path, monkeypatch)

    f1 = tmp_path / "f1.png"
    f2 = tmp_path / "f2.png"
    f1.write_bytes(b"FRAME1")
    f2.write_bytes(b"FRAME2")

    res = m_eng.generate_video(
        prof_studio,
        "Slow dolly forward",
        model="gemini-omni-1.2-flash",
        aspect_ratio="16:9",
        resolution="720p",
        duration_sec=6,
        first_frame=str(f1),
        last_frame=str(f2),
    )

    assert res["ok"] is True
    assert res["items"][0]["interaction_id"] == "inter-omni-1"
    assert Path(res["items"][0]["file_path"]).read_bytes() == b"FTYPMP4_OMNI_BYTES"
    assert res["cost_usd"] == pytest.approx(0.42)

    client = clients[-1]
    assert len(client.files.uploaded) == 2
    assert client.files.get_polls == 2
    inter_call = client.interactions.calls[0]
    assert inter_call["response_format"]["duration"] == "6s"
    assert "starting frame" in inter_call["input"][-1]["text"].lower()

    # Continue interaction via previous_interaction_id without aspect_ratio in response_format
    res2 = m_eng.generate_video(
        prof_studio,
        "Continue pan right",
        model="gemini-omni-1.2-flash",
        duration_sec=5,
        previous_interaction_id="inter-omni-1",
    )
    assert res2["ok"] is True
    inter_call2 = clients[-1].interactions.calls[0]
    assert inter_call2["previous_interaction_id"] == "inter-omni-1"
    assert "aspect_ratio" not in inter_call2["response_format"]

    # Validation guards
    with pytest.raises(engine_mod.EngineConfigError):
        m_eng.generate_video(
            prof_studio,
            "Bad transition",
            model="gemini-omni-1.2-flash",
            last_frame=str(f2),
        )
    with pytest.raises(engine_mod.EngineConfigError):
        m_eng.generate_video(
            prof_vertex,
            "Wrong backend",
            model="gemini-omni-1.2-flash",
        )


def test_media_engine_generate_video_veo(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clients, m_eng, prof_vertex, prof_studio, _ = _setup_profiles(tmp_path, monkeypatch)

    f1 = tmp_path / "start.png"
    f2 = tmp_path / "end.png"
    ref = tmp_path / "style.png"
    f1.write_bytes(b"VEOF1")
    f2.write_bytes(b"VEOF2")
    ref.write_bytes(b"VEOREF")

    res = m_eng.generate_video(
        prof_vertex,
        "Cinematic crane shot",
        model="veo-3.1-generate-001",
        aspect_ratio="16:9",
        resolution="1080p",
        duration_sec=6,
        first_frame=str(f1),
        last_frame=str(f2),
        reference_images=[str(ref)],
        generate_audio=True,
    )

    assert res["ok"] is True
    assert Path(res["items"][0]["file_path"]).read_bytes() == b"FTYPMP4_VEO_BYTES"
    assert res["cost_usd"] == pytest.approx(2.40)

    client = clients[-1]
    assert client.operations.poll_count == 2
    g_call = client.models.calls[0]
    cfg = g_call["config"]
    assert cfg.duration_seconds == 6
    assert cfg.resolution == "1080p"
    assert cfg.generate_audio is True
    assert cfg.last_frame is not None
    assert len(cfg.reference_images) == 1
    assert isinstance(cfg.reference_images[0], types.VideoGenerationReferenceImage)

    with pytest.raises(engine_mod.EngineConfigError):
        m_eng.generate_video(
            prof_studio,
            "Veo requires vertex_ai",
            model="veo-3.1-generate-001",
        )


def test_media_engine_generate_music(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clients, m_eng, prof_vertex, _, _ = _setup_profiles(tmp_path, monkeypatch)

    # Text-only music generation
    res_txt = m_eng.generate_music(
        prof_vertex,
        "Dreamy synthwave at 110 BPM",
        model="lyria-3.5",
    )
    assert res_txt["ok"] is True
    assert Path(res_txt["items"][0]["file_path"]).read_bytes() == b"ID3FAKELIRYA"
    assert res_txt["items"][0]["lyrics"] == "[0:00 - 0:20] Neon rain over Shibuya"
    assert res_txt["cost_usd"] == pytest.approx(0.08)
    assert clients[-1].interactions.calls[0]["input"] == "Dreamy synthwave at 110 BPM"

    # Image-to-music generation
    img_path = tmp_path / "cover.png"
    img_path.write_bytes(b"COVERPNG")
    res_img = m_eng.generate_music(
        prof_vertex,
        "Score matching the moody artwork",
        model="lyria-3-clip-preview",
        reference_images=[str(img_path)],
    )
    assert res_img["cost_usd"] == pytest.approx(0.03)
    payload = clients[-1].interactions.calls[0]["input"]
    assert isinstance(payload, list)
    assert payload[0] == {"type": "text", "text": "Score matching the moody artwork"}
    assert payload[1]["type"] == "image"


def test_media_job_manager_persists_before_done(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _, m_eng, prof_vertex, _, _ = _setup_profiles(tmp_path, monkeypatch)
    persisted_when_checked: list[tuple[int, int]] = []

    def tracking_on_finished(job: media_mod.MediaJob) -> None:
        # Simulate slight I/O delay before marking status="done"
        time.sleep(0.05)
        server_mod._on_media_job_finished(job)

    mgr = media_mod.MediaJobManager(
        media_engine=m_eng,
        on_finished=tracking_on_finished,
    )
    started = mgr.start_job(
        kind="image",
        profile=prof_vertex,
        prompt="Race check storyboard",
        model="gemini-nano-banana-2.1",
        kwargs={"aspect_ratio": "16:9", "image_size": "1K"},
    )
    view = started
    for _ in range(80):
        view = mgr.get_job_view(started["job_id"])
        if view["finished"]:
            persisted_when_checked.append(
                (len(settings.list_media_items()), settings.summarize_usage()["totals"]["media_calls"])
            )
            break
        time.sleep(0.01)

    assert view["status"] == "done"
    assert persisted_when_checked == [(1, 1)]


def test_media_server_tools_chunks_delete_and_agent_calls(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    clients, m_eng, _, _, _ = _setup_profiles(tmp_path, monkeypatch)
    # Use larger PNG payload to test multi-chunk streaming (> 2000 bytes)
    big_png = b"\x89PNG" + (b"ABCD1234" * 320)

    def _make_big_client(**kwargs):
        c = _FakeMediaClient(**kwargs)
        c.models.image_bytes = big_png
        clients.append(c)
        return c

    big_eng = engine_mod.GenAIEngine(
        get_api_key=settings.get_api_key,
        client_factory=_make_big_client,
    )
    big_media = media_mod.MediaEngine(
        genai_engine=big_eng,
        output_dir_fn=settings.get_media_output_dir,
        poll_interval_sec=0.0,
        file_poll_interval_sec=0.0,
    )
    big_mgr = media_mod.MediaJobManager(
        media_engine=big_media,
        on_finished=server_mod._on_media_job_finished,
    )
    monkeypatch.setattr(server_mod, "engine", big_eng)
    monkeypatch.setattr(server_mod, "media_engine", big_media)
    monkeypatch.setattr(server_mod, "media_job_manager", big_mgr)

    # 1. Agent tool: vertex_generate_image
    img_res = asyncio.run(
        server_mod.vertex_generate_image(
            prompt="High detail blueprint",
            aspect_ratio="16:9",
            image_size="1K",
        )
    )
    assert img_res.is_error is False
    img_item = img_res.structured_content["items"][0]
    media_id = img_item["id"]
    img_path = Path(img_item["file_path"])
    assert img_path.read_bytes() == big_png

    # 2. Multi-chunk read via app_get_media_chunk
    assembled = bytearray()
    offset = 0
    chunks = 0
    while True:
        ch_res = asyncio.run(
            server_mod.app_get_media_chunk(media_id=media_id, offset=offset, chunk_size=1000)
        )
        assert ch_res.is_error is False
        sc = ch_res.structured_content
        assembled.extend(base64.b64decode(sc["chunk_base64"]))
        chunks += 1
        if sc["done"]:
            break
        offset = sc["next_offset"]
    assert chunks >= 3
    assert bytes(assembled) == big_png

    missing_res = asyncio.run(server_mod.app_get_media_chunk(media_id="nonexistent-id"))
    assert missing_res.is_error is True

    # 3. app_set_media_dir
    custom_dir = tmp_path / "custom_media_dir"
    dir_res = asyncio.run(server_mod.app_set_media_dir(str(custom_dir)))
    assert dir_res.is_error is False
    assert custom_dir.is_dir()
    assert dir_res.structured_content["media_output_dir"] == str(custom_dir.resolve())

    # 4. Agent tools: vertex_generate_video + vertex_generate_music
    vid_res = asyncio.run(
        server_mod.vertex_generate_video(
            prompt="Sweeping mountain drone shot",
            duration_sec=6,
            profile="AI Studio",
        )
    )
    assert vid_res.is_error is False
    vid_item = vid_res.structured_content["items"][0]
    assert vid_item["interaction_id"] == "inter-omni-1"

    # app_media_job extend routes via previous_interaction_id without upload for ai_studio Omni
    ext_start = asyncio.run(
        server_mod.app_media_job(
            action="start",
            kind="video",
            prompt="Continue shot",
            model="gemini-omni-1.2-flash",
            profile_id=vid_item["profile_id"],
            params={"duration_sec": 4},
            extend_media_id=vid_item["id"],
        )
    )
    assert ext_start.is_error is False
    ext_id = ext_start.structured_content["job_id"]
    for _ in range(50):
        poll = asyncio.run(server_mod.app_media_job(action="poll", job_id=ext_id))
        if poll.structured_content["finished"]:
            break
        time.sleep(0.01)
    assert poll.structured_content["status"] == "done"
    assert clients[-1].files.uploaded == []
    assert clients[-1].interactions.calls[-1]["previous_interaction_id"] == "inter-omni-1"

    mus_res = asyncio.run(
        server_mod.vertex_generate_music(
            prompt="Upbeat ambient electronic",
            model="lyria-3.5",
        )
    )
    assert mus_res.is_error is False
    assert "音频路径:" in mus_res.content[0].text
    assert "Neon rain over Shibuya" in mus_res.content[0].text

    # 5. Usage & deletion behavior
    usage = settings.summarize_usage()
    assert usage["totals"]["calls"] == 4
    assert usage["totals"]["media_calls"] == 1
    assert usage["totals"]["agent_calls"] == 3
    assert len(settings.list_media_items()) == 4

    # delete_file=False removes index record but preserves file on disk
    del_keep = asyncio.run(server_mod.app_delete_media(media_id=media_id, delete_file=False))
    assert del_keep.is_error is False
    assert img_path.is_file()
    assert settings.get_media_item(media_id) is None

    # delete_file=True deletes file on disk too
    vid_path = Path(vid_item["file_path"])
    assert vid_path.is_file()
    del_rm = asyncio.run(server_mod.app_delete_media(media_id=vid_item["id"], delete_file=True))
    assert del_rm.is_error is False
    assert not vid_path.is_file()
