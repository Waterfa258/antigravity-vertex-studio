"""Flow-style Media Studio engine: Image (Nano Banana), Video (Omni 1.2 Flash / Veo 3.1), and Music (Lyria 3.5)."""

import base64
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone
import mimetypes
import os
from pathlib import Path
import re
import tempfile
import threading
import time
from typing import Any, Callable, Optional
import uuid

from google.genai import types

from catalog import estimate_media_cost_usd, normalize_model_id
from engine import EngineConfigError, GenAIEngine, _friendly_api_error
from settings import get_media_output_dir

MAX_MEDIA_ASSET_BYTES = 25 * 1024 * 1024
MAX_STORED_MEDIA_JOBS = 60

DEFAULT_IMAGE_MODEL = "gemini-nano-banana-2.1"
DEFAULT_OMNI_VIDEO_MODEL = "gemini-omni-1.2-flash"
DEFAULT_VEO_VIDEO_MODEL = "veo-3.1-generate-001"
DEFAULT_MUSIC_MODEL = "lyria-3.5"


def _slugify(prompt: str, fallback: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "_", prompt or "").strip("_").lower()
    return cleaned[:36] or fallback


def save_media_bytes(
    data: bytes,
    output_dir: Path,
    kind: str,
    prompt: str,
    ext: str,
    explicit_output_path: str = "",
) -> Path:
    """Persist generated media bytes atomically to disk and return the saved Path."""
    norm_ext = ext if ext.startswith(".") else f".{ext}"
    if explicit_output_path and explicit_output_path.strip():
        target = Path(explicit_output_path).expanduser().resolve()
        target.parent.mkdir(parents=True, exist_ok=True)
    else:
        output_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        slug = _slugify(prompt, kind)
        fname = f"{kind}_{slug}_{stamp}_{uuid.uuid4().hex[:6]}{norm_ext}"
        target = output_dir / fname

    tmp_path = target.with_name(f".{target.name}.tmp.{os.getpid()}.{threading.get_ident()}")
    tmp_path.write_bytes(data)
    os.replace(tmp_path, target)
    return target


def _load_binary_asset(asset: Any) -> tuple[bytes, str, str]:
    """Load bytes, mime_type, and name from a local file path or inline base64 dict."""
    if isinstance(asset, dict):
        name = str(asset.get("name") or "asset").strip() or "asset"
        mime_type = str(asset.get("mime_type") or "").strip()
        b64 = str(asset.get("data_base64") or "").strip()
        if not b64:
            raise EngineConfigError(f"媒体附件 {name} 内容为空。")
        try:
            raw = base64.b64decode(b64, validate=True)
        except Exception as exc:
            raise EngineConfigError(f"媒体附件 {name} 解码失败：{exc}") from exc
        if len(raw) > MAX_MEDIA_ASSET_BYTES:
            raise EngineConfigError(f"媒体附件 {name} 超过 25 MiB 上限。")
        if not mime_type:
            guessed, _ = mimetypes.guess_type(name)
            mime_type = guessed or "application/octet-stream"
        return raw, mime_type, name

    p = Path(str(asset or "")).expanduser()
    if not p.is_file():
        raise EngineConfigError(f"找不到参考媒体文件：{asset}")
    size = p.stat().st_size
    if size > MAX_MEDIA_ASSET_BYTES:
        raise EngineConfigError(f"参考媒体文件 {p.name} 超过 25 MiB 上限。")
    guessed, _ = mimetypes.guess_type(str(p))
    mime_type = guessed or "application/octet-stream"
    return p.read_bytes(), mime_type, p.name


def _ext_for_mime(mime_type: str, default_ext: str) -> str:
    mt = (mime_type or "").lower()
    if "png" in mt:
        return ".png"
    if "jpeg" in mt or "jpg" in mt:
        return ".jpg"
    if "webp" in mt:
        return ".webp"
    if "wav" in mt:
        return ".wav"
    if "mpeg" in mt or "mp3" in mt:
        return ".mp3"
    if "mp4" in mt:
        return ".mp4"
    return default_ext


def _extract_response_images_and_text(response: Any) -> tuple[list[tuple[bytes, str]], str]:
    images: list[tuple[bytes, str]] = []
    text_parts: list[str] = []

    candidates = getattr(response, "candidates", None) or []
    parts = []
    if candidates:
        content = getattr(candidates[0], "content", None)
        parts = getattr(content, "parts", None) or []
    if not parts:
        parts = getattr(response, "parts", None) or []

    for part in parts:
        txt = getattr(part, "text", None)
        if txt and not getattr(part, "thought", False):
            text_parts.append(str(txt))
        inline = getattr(part, "inline_data", None)
        if inline is not None:
            raw = getattr(inline, "data", None)
            mime = str(getattr(inline, "mime_type", "") or "image/png")
            if isinstance(raw, str):
                raw = base64.b64decode(raw)
            if isinstance(raw, (bytes, bytearray)) and raw:
                images.append((bytes(raw), mime))

    return images, "".join(text_parts).strip()


def _extract_interaction_audio_and_text(interaction: Any) -> tuple[bytes, str, str]:
    """Extract generated audio bytes, mime_type, and lyrics/text from a Lyria interaction."""
    audio_bytes = b""
    audio_mime = "audio/mpeg"
    text_parts: list[str] = []

    out_audio = getattr(interaction, "output_audio", None)
    if out_audio is not None:
        raw_data = getattr(out_audio, "data", None)
        if isinstance(raw_data, str) and raw_data:
            audio_bytes = base64.b64decode(raw_data)
        elif isinstance(raw_data, (bytes, bytearray)):
            audio_bytes = bytes(raw_data)
        if getattr(out_audio, "mime_type", None):
            audio_mime = str(out_audio.mime_type)

    out_text = getattr(interaction, "output_text", None)
    if out_text:
        text_parts.append(str(out_text))

    if not audio_bytes:
        for step in getattr(interaction, "steps", None) or []:
            if getattr(step, "type", "") != "model_output":
                continue
            for blk in getattr(step, "content", None) or []:
                btype = getattr(blk, "type", "")
                if btype == "audio" and not audio_bytes:
                    raw_data = getattr(blk, "data", None)
                    if isinstance(raw_data, str) and raw_data:
                        audio_bytes = base64.b64decode(raw_data)
                    elif isinstance(raw_data, (bytes, bytearray)):
                        audio_bytes = bytes(raw_data)
                    if getattr(blk, "mime_type", None):
                        audio_mime = str(blk.mime_type)
                elif btype == "text" and getattr(blk, "text", None):
                    text_parts.append(str(blk.text))

    return audio_bytes, audio_mime, "\n".join(text_parts).strip()


class MediaEngine:
    """Handles Flow-style Image, Video, and Music generation via google-genai."""

    def __init__(
        self,
        genai_engine: GenAIEngine,
        output_dir_fn: Callable[[], Path] = get_media_output_dir,
        poll_interval_sec: float = 5.0,
        file_poll_interval_sec: float = 2.0,
    ) -> None:
        self._genai = genai_engine
        self._output_dir_fn = output_dir_fn
        self.poll_interval_sec = poll_interval_sec
        self.file_poll_interval_sec = file_poll_interval_sec

    def generate_image(
        self,
        profile: dict[str, Any],
        prompt: str,
        *,
        model: str = "",
        aspect_ratio: str = "16:9",
        image_size: str = "1K",
        reference_images: Optional[list[Any]] = None,
        output_path: str = "",
        stage_cb: Optional[Callable[[str], None]] = None,
    ) -> dict[str, Any]:
        prompt_text = (prompt or "").strip()
        if not prompt_text:
            raise EngineConfigError("请输入生图提示词。")

        model_id = normalize_model_id(model or DEFAULT_IMAGE_MODEL)
        if stage_cb:
            stage_cb("连接生成引擎")
        client, meta = self._genai.build_client(
            profile, http_options=types.HttpOptions(timeout=180_000)
        )

        parts: list[types.Part] = []
        for ref in (reference_images or [])[:6]:
            raw, mime, _ = _load_binary_asset(ref)
            parts.append(types.Part.from_bytes(data=raw, mime_type=mime))
        parts.append(types.Part.from_text(text=prompt_text))

        img_cfg_kwargs: dict[str, Any] = {}
        if aspect_ratio and aspect_ratio.strip():
            img_cfg_kwargs["aspect_ratio"] = aspect_ratio.strip()
        if image_size and image_size.strip():
            img_cfg_kwargs["image_size"] = image_size.strip()

        config = types.GenerateContentConfig(
            response_modalities=["TEXT", "IMAGE"],
            image_config=types.ImageConfig(**img_cfg_kwargs) if img_cfg_kwargs else None,
        )

        t0 = time.monotonic()
        if stage_cb:
            stage_cb("正在生成图像")
        try:
            response = client.models.generate_content(
                model=model_id,
                contents=[types.Content(role="user", parts=parts)],
                config=config,
            )
        except Exception as exc:
            raise RuntimeError(
                _friendly_api_error(
                    exc, meta["mode"], meta.get("project", ""), meta.get("location", "")
                )
            ) from exc

        images, companion_text = _extract_response_images_and_text(response)
        if not images:
            raise RuntimeError("模型未返回任何图像内容，请调整提示词或检查当前模型是否支持生图。")

        if stage_cb:
            stage_cb("保存图像到本地")
        out_dir = self._output_dir_fn()
        saved_items: list[dict[str, Any]] = []
        total_cost = estimate_media_cost_usd(
            "image", model_id, image_size=image_size or "1K", count=len(images)
        )
        per_cost = round(total_cost / len(images), 6)

        for idx, (img_bytes, mime) in enumerate(images):
            ext = _ext_for_mime(mime, ".png")
            explicit = output_path if (explicit_single := (output_path and len(images) == 1)) else ""
            if output_path and not explicit_single:
                p_obj = Path(output_path).expanduser()
                explicit = str(p_obj.with_stem(f"{p_obj.stem}_{idx + 1}"))
            saved_path = save_media_bytes(
                img_bytes,
                out_dir,
                "image",
                prompt_text,
                ext,
                explicit_output_path=explicit,
            )
            saved_items.append(
                {
                    "id": uuid.uuid4().hex[:12],
                    "kind": "image",
                    "model": model_id,
                    "mode": meta["mode"],
                    "profile_id": profile["id"],
                    "profile_label": profile["label"],
                    "prompt": prompt_text,
                    "file_path": str(saved_path),
                    "filename": saved_path.name,
                    "mime_type": mime,
                    "size_bytes": len(img_bytes),
                    "aspect_ratio": aspect_ratio or "1:1",
                    "resolution": image_size or "1K",
                    "duration_sec": 0,
                    "interaction_id": "",
                    "lyrics": "",
                    "cost_usd": per_cost,
                }
            )

        return {
            "ok": True,
            "kind": "image",
            "model": model_id,
            "mode": meta["mode"],
            "profile_id": profile["id"],
            "profile_label": profile["label"],
            "items": saved_items,
            "text": companion_text,
            "cost_usd": total_cost,
            "latency_ms": int((time.monotonic() - t0) * 1000),
        }

    def _upload_for_omni(self, client: Any, asset: Any, fallback_ext: str) -> tuple[str, str]:
        if isinstance(asset, str) and (
            asset.startswith("files/")
            or ("generativelanguage.googleapis.com" in asset and "/files/" in asset)
        ):
            m = re.search(r"files/([a-zA-Z0-9_-]+)", asset)
            uri = (
                f"https://generativelanguage.googleapis.com/files/{m.group(1)}"
                if m
                else asset
            )
            guessed, _ = mimetypes.guess_type(asset)
            return uri, guessed or "application/octet-stream"

        temp_path: Optional[Path] = None
        try:
            if isinstance(asset, dict):
                raw, mime, name = _load_binary_asset(asset)
                suffix = Path(name).suffix or _ext_for_mime(mime, fallback_ext)
                fd, tmp_name = tempfile.mkstemp(prefix="vs_upload_", suffix=suffix)
                os.close(fd)
                temp_path = Path(tmp_name)
                temp_path.write_bytes(raw)
                upload_path = str(temp_path)
            else:
                p = Path(str(asset or "")).expanduser()
                if not p.is_file():
                    raise EngineConfigError(f"找不到媒体文件：{asset}")
                upload_path = str(p)
                guessed, _ = mimetypes.guess_type(upload_path)
                mime = guessed or "application/octet-stream"

            uploaded = client.files.upload(file=upload_path)
            file_name = getattr(uploaded, "name", None)
            for _ in range(90):
                state_obj = getattr(uploaded, "state", None)
                state_name = str(getattr(state_obj, "name", state_obj) or "").upper()
                if state_name == "ACTIVE" or not state_name:
                    break
                if state_name == "FAILED":
                    raise RuntimeError(f"文件处理失败：{file_name}")
                time.sleep(self.file_poll_interval_sec)
                if file_name:
                    uploaded = client.files.get(name=file_name)

            uri = str(getattr(uploaded, "uri", "") or "")
            ret_mime = str(getattr(uploaded, "mime_type", "") or mime)
            return uri, ret_mime
        finally:
            if temp_path and temp_path.exists():
                try:
                    temp_path.unlink()
                except OSError:
                    pass

    def _generate_video_omni(
        self,
        profile: dict[str, Any],
        client: Any,
        meta: dict[str, str],
        model_id: str,
        prompt_text: str,
        *,
        aspect_ratio: str,
        resolution: str,
        duration_sec: int,
        first_frame: Any,
        last_frame: Any,
        reference_images: list[Any],
        extend_video: Any,
        previous_interaction_id: str,
        output_path: str,
        stage_cb: Optional[Callable[[str], None]],
    ) -> dict[str, Any]:
        if last_frame and not first_frame:
            raise EngineConfigError("指定尾帧（last_frame）时必须同时提供首帧（first_frame）。")

        dur = int(duration_sec or 8)
        if dur < 3 or dur > 15:
            raise EngineConfigError(f"Omni 1.2 Flash 视频时长需在 3–15 秒之间（当前 {dur} 秒）。")
        if (first_frame and last_frame) or extend_video or previous_interaction_id:
            if dur > 10:
                raise EngineConfigError("首尾帧转场或视频续写单次时长上限为 10 秒。")
        if len(reference_images) > 6:
            raise EngineConfigError("参考图片最多支持 6 张。")

        res_norm = (resolution or "720p").strip().lower()
        if res_norm not in ("360p", "720p", "1080p", "4k"):
            res_norm = "720p"

        if stage_cb:
            stage_cb("上传参考素材")
        input_parts: list[dict[str, Any]] = []
        f1_uri = ""
        f1_mime = ""
        if first_frame:
            f1_uri, f1_mime = self._upload_for_omni(client, first_frame, ".png")
            input_parts.append({"type": "image", "uri": f1_uri, "mime_type": f1_mime})
        if last_frame:
            if last_frame == first_frame and f1_uri:
                input_parts.append({"type": "image", "uri": f1_uri, "mime_type": f1_mime})
            else:
                f2_uri, f2_mime = self._upload_for_omni(client, last_frame, ".png")
                input_parts.append({"type": "image", "uri": f2_uri, "mime_type": f2_mime})
        for ref in reference_images:
            r_uri, r_mime = self._upload_for_omni(client, ref, ".png")
            input_parts.append({"type": "image", "uri": r_uri, "mime_type": r_mime})
        if extend_video:
            v_uri, v_mime = self._upload_for_omni(client, extend_video, ".mp4")
            input_parts.append({"type": "video", "uri": v_uri, "mime_type": v_mime})

        def _append_hint(txt: str, hint: str) -> str:
            if not txt:
                return hint
            sep = "" if txt[-1] in ".!?。！？" else "."
            return f"{txt}{sep} {hint}"

        final_prompt = prompt_text
        if extend_video or previous_interaction_id:
            if not any(k in final_prompt.lower() for k in ("extend", "continue", "续写", "延续")):
                final_prompt = f"Extend this video. {final_prompt}".strip()
        elif first_frame and last_frame:
            if "first frame" not in final_prompt.lower():
                final_prompt = _append_hint(
                    final_prompt,
                    "Use the first image as the starting frame and the second image as the final frame.",
                )
        elif first_frame:
            if "first frame" not in final_prompt.lower():
                final_prompt = _append_hint(final_prompt, "Use the first image as the starting frame.")

        input_parts.append({"type": "text", "text": final_prompt})

        video_cfg: dict[str, Any] = {
            "type": "video",
            "delivery": "uri",
            "duration": f"{dur}s",
            "resolution": res_norm,
        }
        if not previous_interaction_id:
            video_cfg["aspect_ratio"] = aspect_ratio or "16:9"

        create_kwargs: dict[str, Any] = {
            "model": model_id,
            "input": input_parts,
            "response_format": video_cfg,
        }
        if previous_interaction_id:
            create_kwargs["previous_interaction_id"] = previous_interaction_id

        t0 = time.monotonic()
        if stage_cb:
            stage_cb("正在生成视频（约需 1–3 分钟）")
        try:
            interaction = client.interactions.create(**create_kwargs)
        except Exception as exc:
            raise RuntimeError(
                _friendly_api_error(
                    exc, meta["mode"], meta.get("project", ""), meta.get("location", "")
                )
            ) from exc

        out_video = getattr(interaction, "output_video", None)
        if out_video is None:
            raise RuntimeError("视频生成未返回视频内容，请调整提示词或检查区域可用性。")

        if stage_cb:
            stage_cb("下载并保存视频")
        video_uri = getattr(out_video, "uri", None)
        raw_data = getattr(out_video, "data", None)
        if video_uri:
            video_bytes = client.files.download(file=video_uri)
        elif isinstance(raw_data, str) and raw_data:
            video_bytes = base64.b64decode(raw_data)
        elif isinstance(raw_data, (bytes, bytearray)):
            video_bytes = bytes(raw_data)
        else:
            raise RuntimeError("生成的视频对象缺少可下载的 URI 或字节数据。")

        saved_path = save_media_bytes(
            bytes(video_bytes),
            self._output_dir_fn(),
            "video",
            prompt_text or "omni_video",
            ".mp4",
            explicit_output_path=output_path,
        )
        cost = estimate_media_cost_usd(
            "video", model_id, duration_sec=dur, resolution=res_norm
        )
        item = {
            "id": uuid.uuid4().hex[:12],
            "kind": "video",
            "model": model_id,
            "mode": meta["mode"],
            "profile_id": profile["id"],
            "profile_label": profile["label"],
            "prompt": prompt_text,
            "file_path": str(saved_path),
            "filename": saved_path.name,
            "mime_type": "video/mp4",
            "size_bytes": len(video_bytes),
            "aspect_ratio": aspect_ratio or "16:9",
            "resolution": res_norm,
            "duration_sec": dur,
            "interaction_id": str(getattr(interaction, "id", "") or ""),
            "lyrics": "",
            "cost_usd": cost,
        }
        return {
            "ok": True,
            "kind": "video",
            "model": model_id,
            "mode": meta["mode"],
            "profile_id": profile["id"],
            "profile_label": profile["label"],
            "items": [item],
            "text": "",
            "cost_usd": cost,
            "latency_ms": int((time.monotonic() - t0) * 1000),
        }

    def _generate_video_veo(
        self,
        profile: dict[str, Any],
        client: Any,
        meta: dict[str, str],
        model_id: str,
        prompt_text: str,
        *,
        aspect_ratio: str,
        resolution: str,
        duration_sec: int,
        first_frame: Any,
        last_frame: Any,
        reference_images: list[Any],
        extend_video: Any,
        generate_audio: bool,
        output_path: str,
        cancel_event: Optional[threading.Event],
        stage_cb: Optional[Callable[[str], None]],
    ) -> dict[str, Any]:
        if last_frame and not first_frame:
            raise EngineConfigError("指定尾帧（last_frame）时必须同时提供首帧（first_frame）。")

        dur = int(duration_sec or 6)
        if dur < 4 or dur > 8:
            dur = max(4, min(8, dur))

        res_norm = (resolution or "720p").strip().lower()
        if res_norm not in ("720p", "1080p"):
            res_norm = "720p"

        def _to_sdk_image(asset: Any) -> types.Image:
            raw, mime, _ = _load_binary_asset(asset)
            return types.Image(image_bytes=raw, mime_type=mime)

        first_img = _to_sdk_image(first_frame) if first_frame else None
        last_img = _to_sdk_image(last_frame) if last_frame else None
        ref_objs = [
            types.VideoGenerationReferenceImage(
                image=_to_sdk_image(ref),
                reference_type=types.VideoGenerationReferenceType.ASSET,
            )
            for ref in reference_images[:3]
        ]

        extend_vid_obj: Optional[types.Video] = None
        if extend_video:
            if isinstance(extend_video, str) and extend_video.startswith("gs://"):
                extend_vid_obj = types.Video(uri=extend_video, mime_type="video/mp4")
            else:
                v_raw, v_mime, _ = _load_binary_asset(extend_video)
                extend_vid_obj = types.Video(video_bytes=v_raw, mime_type=v_mime)

        source = types.GenerateVideosSource(
            prompt=prompt_text or None,
            image=first_img,
            video=extend_vid_obj,
        )
        cfg_kwargs: dict[str, Any] = {
            "number_of_videos": 1,
            "aspect_ratio": aspect_ratio or "16:9",
            "duration_seconds": dur,
            "resolution": res_norm,
            "generate_audio": bool(generate_audio),
        }
        if last_img is not None:
            cfg_kwargs["last_frame"] = last_img
        if ref_objs:
            cfg_kwargs["reference_images"] = ref_objs
        config = types.GenerateVideosConfig(**cfg_kwargs)

        t0 = time.monotonic()
        if stage_cb:
            stage_cb("已提交 Veo 任务，等待渲染")
        try:
            operation = client.models.generate_videos(
                model=model_id,
                source=source,
                config=config,
            )
            while not getattr(operation, "done", False):
                if cancel_event is not None and cancel_event.is_set():
                    raise InterruptedError("用户已取消视频生成。")
                time.sleep(self.poll_interval_sec)
                operation = client.operations.get(operation)
        except InterruptedError:
            raise
        except Exception as exc:
            raise RuntimeError(
                _friendly_api_error(
                    exc, meta["mode"], meta.get("project", ""), meta.get("location", "")
                )
            ) from exc

        op_error = getattr(operation, "error", None)
        if op_error:
            raise RuntimeError(f"Veo 任务失败：{op_error}")

        op_resp = getattr(operation, "response", None)
        gen_videos = getattr(op_resp, "generated_videos", None) or []
        if not gen_videos or getattr(gen_videos[0], "video", None) is None:
            raise RuntimeError("Veo 未返回任何视频结果。")

        vid_obj = gen_videos[0].video
        video_bytes = getattr(vid_obj, "video_bytes", None)
        if not video_bytes and getattr(vid_obj, "uri", None):
            video_bytes = client.files.download(file=vid_obj.uri)
        if not video_bytes:
            raise RuntimeError("Veo 返回的视频缺少可用字节数据。")

        if stage_cb:
            stage_cb("保存视频到本地")
        saved_path = save_media_bytes(
            bytes(video_bytes),
            self._output_dir_fn(),
            "video",
            prompt_text or "veo_video",
            ".mp4",
            explicit_output_path=output_path,
        )
        cost = estimate_media_cost_usd(
            "video",
            model_id,
            duration_sec=dur,
            resolution=res_norm,
            generate_audio=generate_audio,
        )
        item = {
            "id": uuid.uuid4().hex[:12],
            "kind": "video",
            "model": model_id,
            "mode": meta["mode"],
            "profile_id": profile["id"],
            "profile_label": profile["label"],
            "prompt": prompt_text,
            "file_path": str(saved_path),
            "filename": saved_path.name,
            "mime_type": str(getattr(vid_obj, "mime_type", "") or "video/mp4"),
            "size_bytes": len(video_bytes),
            "aspect_ratio": aspect_ratio or "16:9",
            "resolution": res_norm,
            "duration_sec": dur,
            "interaction_id": "",
            "lyrics": "",
            "cost_usd": cost,
        }
        return {
            "ok": True,
            "kind": "video",
            "model": model_id,
            "mode": meta["mode"],
            "profile_id": profile["id"],
            "profile_label": profile["label"],
            "items": [item],
            "text": "",
            "cost_usd": cost,
            "latency_ms": int((time.monotonic() - t0) * 1000),
        }

    def generate_video(
        self,
        profile: dict[str, Any],
        prompt: str,
        *,
        model: str = "",
        aspect_ratio: str = "16:9",
        resolution: str = "720p",
        duration_sec: int = 8,
        first_frame: Any = None,
        last_frame: Any = None,
        reference_images: Optional[list[Any]] = None,
        extend_video: Any = None,
        previous_interaction_id: str = "",
        generate_audio: bool = True,
        output_path: str = "",
        cancel_event: Optional[threading.Event] = None,
        stage_cb: Optional[Callable[[str], None]] = None,
    ) -> dict[str, Any]:
        mode = str(profile.get("mode") or "vertex_ai")
        default_model = (
            DEFAULT_OMNI_VIDEO_MODEL if mode == "ai_studio" else DEFAULT_VEO_VIDEO_MODEL
        )
        model_id = normalize_model_id(model or default_model)
        prompt_text = (prompt or "").strip()
        if not prompt_text and not first_frame and not extend_video:
            raise EngineConfigError("请输入视频描述提示词或提供首帧图像。")

        is_omni = "omni" in model_id.lower()
        if is_omni and mode != "ai_studio":
            raise EngineConfigError(
                f"模型 `{model_id}` 仅适用于 Google AI Studio 模式；Vertex AI 模式请选用 `veo-3.1-generate-001` 或 `veo-3.1-fast-generate-001`。"
            )
        if not is_omni and mode == "ai_studio":
            raise EngineConfigError(
                f"Google AI Studio 模式请使用 `gemini-omni-1.2-flash` 生成视频；`{model_id}` 需在 Vertex AI 模式下使用。"
            )

        client, meta = self._genai.build_client(
            profile, http_options=types.HttpOptions(timeout=600_000)
        )
        refs = [r for r in (reference_images or []) if r]
        if is_omni:
            return self._generate_video_omni(
                profile,
                client,
                meta,
                model_id,
                prompt_text,
                aspect_ratio=aspect_ratio,
                resolution=resolution,
                duration_sec=duration_sec,
                first_frame=first_frame,
                last_frame=last_frame,
                reference_images=refs,
                extend_video=extend_video,
                previous_interaction_id=previous_interaction_id,
                output_path=output_path,
                stage_cb=stage_cb,
            )
        return self._generate_video_veo(
            profile,
            client,
            meta,
            model_id,
            prompt_text,
            aspect_ratio=aspect_ratio,
            resolution=resolution,
            duration_sec=duration_sec,
            first_frame=first_frame,
            last_frame=last_frame,
            reference_images=refs,
            extend_video=extend_video,
            generate_audio=generate_audio,
            output_path=output_path,
            cancel_event=cancel_event,
            stage_cb=stage_cb,
        )

    def generate_music(
        self,
        profile: dict[str, Any],
        prompt: str,
        *,
        model: str = "",
        reference_images: Optional[list[Any]] = None,
        output_path: str = "",
        stage_cb: Optional[Callable[[str], None]] = None,
    ) -> dict[str, Any]:
        prompt_text = (prompt or "").strip()
        if not prompt_text:
            raise EngineConfigError("请输入音乐风格、歌词或编曲提示词。")

        model_id = normalize_model_id(model or DEFAULT_MUSIC_MODEL)
        if stage_cb:
            stage_cb("连接 Lyria 音乐引擎")
        client, meta = self._genai.build_client(
            profile, http_options=types.HttpOptions(timeout=300_000)
        )

        refs = [r for r in (reference_images or []) if r][:10]
        if refs:
            input_payload: Any = [{"type": "text", "text": prompt_text}]
            for ref in refs:
                raw, mime, _ = _load_binary_asset(ref)
                input_payload.append(
                    {
                        "type": "image",
                        "mime_type": mime,
                        "data": base64.b64encode(raw).decode("ascii"),
                    }
                )
        else:
            input_payload = prompt_text

        t0 = time.monotonic()
        if stage_cb:
            stage_cb("正在谱曲与混音")
        try:
            interaction = client.interactions.create(model=model_id, input=input_payload)
        except Exception as exc:
            raise RuntimeError(
                _friendly_api_error(
                    exc, meta["mode"], meta.get("project", ""), meta.get("location", "")
                )
            ) from exc

        audio_bytes, audio_mime, lyrics_text = _extract_interaction_audio_and_text(interaction)
        if not audio_bytes:
            raise RuntimeError("音乐生成未返回音频数据，请调整提示词或检查当前配置权限。")

        if stage_cb:
            stage_cb("保存音频到本地")
        ext = _ext_for_mime(audio_mime, ".mp3")
        saved_path = save_media_bytes(
            audio_bytes,
            self._output_dir_fn(),
            "music",
            prompt_text,
            ext,
            explicit_output_path=output_path,
        )
        cost = estimate_media_cost_usd("music", model_id, count=1)
        item = {
            "id": uuid.uuid4().hex[:12],
            "kind": "music",
            "model": model_id,
            "mode": meta["mode"],
            "profile_id": profile["id"],
            "profile_label": profile["label"],
            "prompt": prompt_text,
            "file_path": str(saved_path),
            "filename": saved_path.name,
            "mime_type": audio_mime,
            "size_bytes": len(audio_bytes),
            "aspect_ratio": "",
            "resolution": "",
            "duration_sec": 0,
            "interaction_id": str(getattr(interaction, "id", "") or ""),
            "lyrics": lyrics_text,
            "cost_usd": cost,
        }
        return {
            "ok": True,
            "kind": "music",
            "model": model_id,
            "mode": meta["mode"],
            "profile_id": profile["id"],
            "profile_label": profile["label"],
            "items": [item],
            "text": lyrics_text,
            "cost_usd": cost,
            "latency_ms": int((time.monotonic() - t0) * 1000),
        }


@dataclass
class MediaJob:
    job_id: str
    kind: str
    profile_id: str
    profile_label: str
    mode: str
    model: str
    prompt: str
    status: str = "running"
    stage: str = "准备中"
    items: list[dict[str, Any]] = field(default_factory=list)
    text: str = ""
    cost_usd: float = 0.0
    error: Optional[str] = None
    started_at: float = field(default_factory=time.monotonic)
    finished_at: Optional[float] = None
    cancel_event: threading.Event = field(default_factory=threading.Event)

    def to_view(self) -> dict[str, Any]:
        end_t = self.finished_at or time.monotonic()
        return {
            "job_id": self.job_id,
            "kind": self.kind,
            "profile_id": self.profile_id,
            "profile_label": self.profile_label,
            "mode": self.mode,
            "model": self.model,
            "status": self.status,
            "stage": self.stage,
            "finished": self.status in ("done", "error", "cancelled"),
            "items": list(self.items),
            "text": self.text,
            "cost_usd": self.cost_usd,
            "latency_ms": int(max(0.0, end_t - self.started_at) * 1000),
            "error": self.error,
        }


class MediaJobManager:
    """Runs Image / Video / Music generation jobs in background threads for UI polling."""

    def __init__(
        self,
        media_engine: MediaEngine,
        on_finished: Optional[Callable[[MediaJob], None]] = None,
    ) -> None:
        self._media = media_engine
        self._on_finished = on_finished
        self._lock = threading.Lock()
        self._jobs: dict[str, MediaJob] = {}
        self._executor = ThreadPoolExecutor(max_workers=3, thread_name_prefix="vertex-media")

    def start_job(
        self,
        *,
        kind: str,
        profile: dict[str, Any],
        prompt: str,
        model: str = "",
        kwargs: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        k = (kind or "image").strip().lower()
        mode = str(profile.get("mode") or "vertex_ai")
        if not model:
            if k == "image":
                model = DEFAULT_IMAGE_MODEL
            elif k == "video":
                model = (
                    DEFAULT_OMNI_VIDEO_MODEL
                    if mode == "ai_studio"
                    else DEFAULT_VEO_VIDEO_MODEL
                )
            else:
                model = DEFAULT_MUSIC_MODEL

        job_id = uuid.uuid4().hex[:12]
        job = MediaJob(
            job_id=job_id,
            kind=k,
            profile_id=str(profile["id"]),
            profile_label=str(profile["label"]),
            mode=mode,
            model=normalize_model_id(model),
            prompt=prompt,
        )
        with self._lock:
            if len(self._jobs) >= MAX_STORED_MEDIA_JOBS:
                done_ids = [
                    jid
                    for jid, j in self._jobs.items()
                    if j.status in ("done", "error", "cancelled")
                ]
                for jid in done_ids[: max(1, len(self._jobs) - MAX_STORED_MEDIA_JOBS + 1)]:
                    self._jobs.pop(jid, None)
            self._jobs[job_id] = job

        self._executor.submit(self._run_job, job, profile, dict(kwargs or {}))
        return job.to_view()

    def _set_stage(self, job: MediaJob, stage: str) -> None:
        with self._lock:
            job.stage = stage

    def _run_job(
        self,
        job: MediaJob,
        profile: dict[str, Any],
        kw: dict[str, Any],
    ) -> None:
        try:
            stage_cb = lambda s: self._set_stage(job, s)  # noqa: E731
            if job.kind == "image":
                res = self._media.generate_image(
                    profile,
                    job.prompt,
                    model=job.model,
                    aspect_ratio=str(kw.get("aspect_ratio") or "16:9"),
                    image_size=str(kw.get("image_size") or "1K"),
                    reference_images=kw.get("reference_images"),
                    stage_cb=stage_cb,
                )
            elif job.kind == "video":
                res = self._media.generate_video(
                    profile,
                    job.prompt,
                    model=job.model,
                    aspect_ratio=str(kw.get("aspect_ratio") or "16:9"),
                    resolution=str(kw.get("resolution") or "720p"),
                    duration_sec=int(kw.get("duration_sec") or 8),
                    first_frame=kw.get("first_frame"),
                    last_frame=kw.get("last_frame"),
                    reference_images=kw.get("reference_images"),
                    extend_video=kw.get("extend_video"),
                    previous_interaction_id=str(kw.get("previous_interaction_id") or ""),
                    generate_audio=bool(kw.get("generate_audio", True)),
                    cancel_event=job.cancel_event,
                    stage_cb=stage_cb,
                )
            elif job.kind == "music":
                res = self._media.generate_music(
                    profile,
                    job.prompt,
                    model=job.model,
                    reference_images=kw.get("reference_images"),
                    stage_cb=stage_cb,
                )
            else:
                raise EngineConfigError(f"不支持的媒体类型：{job.kind}")

            cancelled = False
            with self._lock:
                if job.cancel_event.is_set():
                    job.status = "cancelled"
                    job.stage = "已取消"
                    job.finished_at = time.monotonic()
                    cancelled = True
                else:
                    job.stage = "正在保存记录"
                    job.items = list(res.get("items") or [])
                    job.text = str(res.get("text") or "")
                    job.cost_usd = float(res.get("cost_usd") or 0.0)
                    job.finished_at = time.monotonic()

            if not cancelled:
                if self._on_finished is not None:
                    try:
                        self._on_finished(job)
                    except Exception:
                        pass
                with self._lock:
                    if job.cancel_event.is_set():
                        job.status = "cancelled"
                        job.stage = "已取消"
                    else:
                        job.status = "done"
                        job.stage = "已完成"
        except InterruptedError:
            with self._lock:
                job.status = "cancelled"
                job.stage = "已取消"
                job.finished_at = time.monotonic()
        except Exception as exc:
            with self._lock:
                job.status = "cancelled" if job.cancel_event.is_set() else "error"
                job.stage = "失败"
                job.error = str(exc)
                job.finished_at = time.monotonic()

    def get_job_view(self, job_id: str) -> dict[str, Any]:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                raise EngineConfigError(f"找不到媒体生成任务 {job_id}。")
            return job.to_view()

    def cancel_job(self, job_id: str) -> dict[str, Any]:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                raise EngineConfigError(f"找不到媒体生成任务 {job_id}。")
            job.cancel_event.set()
            if job.status == "running":
                job.status = "cancelled"
                job.stage = "已取消"
                job.finished_at = time.monotonic()
            return job.to_view()
