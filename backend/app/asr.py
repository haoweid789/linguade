"""语音链路适配层
计划书设计：Whisper 德语识别（昇腾 AI 云服务部署）→ 转写文本 → 前端三维评分。
后端职责：把音频转发给已部署的 ASR 推理服务（ASR_BASE_URL）；未配置外部服务时，
可在本机用 Vosk 德语模型转写（ASR_LOCAL_MODEL），避免公网浏览器 SpeechRecognition
依赖 Google 语音服务导致「语音识别没有完成」。
"""
import asyncio
import base64
import hashlib
import json
import os
import subprocess
import tempfile
from functools import lru_cache

import httpx

from . import cache
from .config import settings


def local_ready() -> bool:
    """本机 Vosk 模型是否已挂载可用。"""
    return bool(settings.asr_local_model and os.path.isdir(settings.asr_local_model))


def available() -> bool:
    """后端是否有任何可用转写通道（外部 Whisper 或本机 Vosk）。"""
    return bool(settings.asr_base_url) or local_ready()


@lru_cache(maxsize=1)
def _local_model():
    from vosk import Model
    return Model(settings.asr_local_model)


def _ffmpeg_exe() -> str:
    """优先用系统 ffmpeg；容器内没有时用 imageio-ffmpeg 自带的静态二进制。"""
    import shutil

    found = shutil.which("ffmpeg")
    if found:
        return found
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def _decode_to_pcm(audio_bytes: bytes, fmt: str) -> bytes:
    """把浏览器录音（webm/ogg/mp4 等）转成 Vosk 要求的 16kHz 单声道 PCM。"""
    suffix = "." + (fmt or "webm").lower().lstrip(".")
    with tempfile.NamedTemporaryFile(suffix=suffix) as f:
        f.write(audio_bytes)
        f.flush()
        proc = subprocess.run(
            [_ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-i", f.name,
             "-f", "s16le", "-ac", "1", "-ar", "16000", "-"],
            capture_output=True,
            timeout=30,
            check=False,
        )
    if proc.returncode != 0 or not proc.stdout:
        raise RuntimeError("音频解码失败：请确认录音格式有效")
    return proc.stdout


def _transcribe_local(audio_bytes: bytes, fmt: str) -> dict:
    from vosk import KaldiRecognizer

    model = _local_model()
    rec = KaldiRecognizer(model, 16000)
    rec.SetWords(False)
    rec.AcceptWaveform(_decode_to_pcm(audio_bytes, fmt))
    out = json.loads(rec.FinalResult() or "{}")
    return {"text": (out.get("text") or "").strip(), "confidence": None, "source": "vosk-local"}


async def _transcribe_remote(audio_bytes: bytes, fmt: str, lang: str) -> dict:
    async with httpx.AsyncClient(timeout=60) as cli:
        headers = {}
        if settings.asr_api_key:
            headers["Authorization"] = "Bearer " + settings.asr_api_key
        r = await cli.post(
            settings.asr_base_url.rstrip("/") + "/v1/asr",
            headers=headers,
            json={"audio": base64.b64encode(audio_bytes).decode(), "format": fmt, "language": lang},
        )
        r.raise_for_status()
        return r.json()


async def transcribe(audio_bytes: bytes, fmt: str = "webm", lang: str = "de") -> dict:
    """优先调用外部 Whisper 服务；不可用时回落到本机 Vosk 德语模型。"""
    if not available():
        raise RuntimeError(
            "ASR 未配置：请设置 LINGUANG_ASR_BASE_URL（外部 Whisper）"
            " 或 LINGUANG_ASR_LOCAL_MODEL（本机 Vosk 模型目录）"
        )
    key = "asr:" + hashlib.sha1(audio_bytes).hexdigest()[:16]
    hit = await cache.get(key)
    if hit:
        return hit

    out = None
    if settings.asr_base_url:
        try:
            out = await _transcribe_remote(audio_bytes, fmt, lang)
        except Exception:
            if not local_ready():
                raise
    if out is None:
        # CPU 推理不能阻塞事件循环
        out = await asyncio.to_thread(_transcribe_local, audio_bytes, fmt)

    await cache.set(key, out, ttl=3600)
    return out
