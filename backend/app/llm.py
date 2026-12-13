"""大模型适配层：OpenAI 兼容 / Azure OpenAI / 自定义完整地址
带 Redis 结果缓存与超时降级；另提供 SSE 流式生成器。"""
import base64
import json
import re
import struct
import time
import zlib

import httpx

from . import cache
from .config import settings

TIMEOUT = 45.0
STYLES = ("openai", "azure", "custom")
CHANNELS = ("llm", "vision")


def _test_image_data_uri(w=320, h=200):
    """视觉连通性测试图：320×200 棋盘格 PNG（约 1KB）。

    部分中转站会拒绝 1×1 占位图（400 invalid request），必须用真实尺寸
    才能验证「模型接受 image_url」，避免把可用通道误判为失败。
    """
    rows = []
    for y in range(h):
        row = bytearray([0])
        for x in range(w):
            dark = ((x // 20) + (y // 20)) % 2 == 0
            row += b"\x28\x3c\x5a" if dark else b"\xeb\xf0\xf8"
        rows.append(bytes(row))
    raw = b"".join(rows)

    def chunk(tag, data):
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(raw, 9))
           + chunk(b"IEND", b""))
    return "data:image/png;base64," + base64.b64encode(png).decode()


_TEST_PNG = _test_image_data_uri()


def vision_ready() -> bool:
    """视觉通道是否可用（服务地址与 Key 都齐）。

    留空 = 回落到文本通道，因此这里不做「部分配置」判断：只填了地址没填 Key 视为未配置。
    """
    return bool((settings.vision_base_url or "").strip() and (settings.vision_api_key or "").strip())


def channel_ready(channel: str = "llm") -> bool:
    return vision_ready() if channel == "vision" else bool(settings.llm_base_url and settings.llm_api_key)


def _channel_cfg(channel: str) -> tuple[str, str, str, str, str]:
    """返回 (base, key, model, style, api_version)。

    channel="vision" 且视觉通道完整时用 vision_*；否则回落 llm_*（保持既有部署行为不变）。
    """
    if channel == "vision" and vision_ready():
        return ((settings.vision_base_url or "").strip(), settings.vision_api_key or "",
                (settings.vision_model or "").strip() or (settings.llm_model or ""),
                (settings.vision_api_style or "openai"), (settings.vision_api_version or "2024-02-15-preview"))
    return ((settings.llm_base_url or "").strip(), settings.llm_api_key or "",
            (settings.llm_model or "").strip(), (settings.llm_api_style or "openai"),
            (settings.llm_api_version or "2024-02-15-preview"))


def build_request(channel: str = "llm") -> tuple[str, str, dict]:
    """按接口类型生成 (style, url, headers)。

    channel="llm"（默认）走文本通道；"vision" 在视觉通道配置完整时走视觉通道，否则回落文本通道。

    openai：Bearer；base 自动补 /chat/completions，已含该路径则原样使用。
    azure ：api-key；{endpoint}/openai/deployments/{model}/chat/completions?api-version=…
    custom：Bearer；完整地址原样请求，不补路径（华为云 MaaS 部署地址 / 自建网关）。
    """
    base, key, model, style, api_version = _channel_cfg(channel)
    style = (style or "openai").strip().lower()
    if style not in STYLES:
        style = "openai"
    headers = {"Content-Type": "application/json"}
    if style == "azure":
        endpoint = base.rstrip("/")
        ver = (api_version or "2024-02-15-preview").strip()
        url = f"{endpoint}/openai/deployments/{model}/chat/completions?api-version={ver}"
        headers["api-key"] = key
    elif style == "custom":
        url = base
        headers["Authorization"] = f"Bearer {key}"
    else:
        url = base.rstrip("/")
        if "/chat/completions" not in url:
            url += "/chat/completions"
        headers["Authorization"] = f"Bearer {key}"
    return style, url, headers


def _payload(messages: list[dict], temperature: float, stream: bool,
             channel: str = "llm", max_tokens: int | None = None) -> dict:
    _, _, model, _, _ = _channel_cfg(channel)
    body = {"model": model, "messages": messages,
            "temperature": temperature, "stream": stream}
    if max_tokens:
        body["max_tokens"] = int(max_tokens)
    return body


async def chat(messages: list[dict], temperature: float = 0.7,
               cache_key: str | None = None, cache_ttl: int = 300,
               timeout: float | None = None, channel: str = "llm",
               max_tokens: int | None = None) -> str:
    if not channel_ready(channel):
        raise RuntimeError("LLM 未配置：请设置 LINGUANG_LLM_BASE_URL / LINGUANG_LLM_API_KEY")
    if cache_key:
        hit = await cache.get(cache_key)
        if hit is not None:
            return hit
    _, url, headers = build_request(channel)
    async with httpx.AsyncClient(timeout=timeout or TIMEOUT) as cli:
        r = await cli.post(url, headers=headers,
                           json=_payload(messages, temperature, False, channel, max_tokens))
        r.raise_for_status()
        txt = r.json()["choices"][0]["message"]["content"].strip()
    if cache_key:
        await cache.set(cache_key, txt, cache_ttl)
    return txt


async def chat_stream(messages: list[dict], temperature: float = 0.7):
    """流式对话：逐块产出增量文本（供 SSE 端点使用）"""
    if not channel_ready("llm"):
        raise RuntimeError("LLM 未配置：请设置 LINGUANG_LLM_BASE_URL / LINGUANG_LLM_API_KEY")
    _, url, headers = build_request("llm")
    async with httpx.AsyncClient(timeout=TIMEOUT) as cli:
        async with cli.stream("POST", url, headers=headers,
                              json=_payload(messages, temperature, True, "llm")) as r:
            r.raise_for_status()
            async for line in r.aiter_lines():
                if not line or not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                try:
                    delta = json.loads(data)["choices"][0].get("delta", {}).get("content")
                except (json.JSONDecodeError, KeyError, IndexError):
                    continue
                if delta:
                    yield delta


def _style_hint(style: str) -> str:
    if style == "azure":
        return "Azure：服务地址填资源 Endpoint，模型名填 deployment 名，API 版本默认 2024-02-15-preview"
    if style == "custom":
        return "自定义：地址原样请求，不会自动补 /chat/completions；适合华为云 MaaS 部署地址或自建网关"
    return "OpenAI 兼容：地址可填到 /v1，也可直接填完整 /chat/completions 地址"


def _safe_error(e: Exception) -> str:
    s = str(e)
    s = re.sub(r"\?[^ \"]+", "?…", s)      # 去掉查询串里可能存在的 token
    return s[:400]


async def test_connection(channel: str = "llm") -> dict:
    """真实调用一次模型，返回可诊断结果；不返回密钥与完整 URL。

    channel="vision" 时测视觉通道：发一张 320×200 占位图，验证模型确实接受 image_url，
    这样「模型不支持图片」能在管理端当场暴露，而不是等到用户拍照失败。
    """
    style, _, _ = build_request(channel)
    base, _, model, _, _ = _channel_cfg(channel)
    hint = _style_hint(style)
    if not base or not channel_ready(channel):
        return {"ok": False, "stage": "config", "style": style, "model": model,
                "message": "服务地址或 API Key 未填齐", "hint": hint}
    t0 = time.perf_counter()
    if channel == "vision":
        messages = [
            {"role": "system", "content": "Connection test. Reply with the single word OK."},
            {"role": "user", "content": [
                {"type": "text", "text": "ping"},
                {"type": "image_url", "image_url": {"url": _TEST_PNG}},
            ]},
        ]
    else:
        messages = [{"role": "system", "content": "This is a connection test. Reply with the single word OK."},
                    {"role": "user", "content": "ping"}]
    try:
        reply = await chat(
            messages, temperature=0, cache_key=None, timeout=20, channel=channel,
        )
        return {
            "ok": True, "stage": "ok", "style": style, "model": model,
            "latency_ms": int((time.perf_counter() - t0) * 1000),
            "reply": (reply or "").strip()[:120], "hint": hint,
        }
    except httpx.HTTPStatusError as e:
        detail = ""
        try:
            detail = (e.response.text or "").strip()[:400]
        except Exception:
            pass
        return {
            "ok": False, "stage": "request", "style": style, "model": model,
            "http_status": e.response.status_code,
            "latency_ms": int((time.perf_counter() - t0) * 1000),
            "message": f"HTTP {e.response.status_code}" + (f" · {detail}" if detail else ""),
            "hint": hint,
        }
    except Exception as e:
        return {
            "ok": False, "stage": "request", "style": style, "model": model,
            "latency_ms": int((time.perf_counter() - t0) * 1000),
            "message": _safe_error(e), "hint": hint,
        }


def grammar_prompt(sentence: str) -> list[dict]:
    return [
        {"role": "system", "content": (
            "你是德语语法纠错引擎。输入一句德语，输出严格的 JSON 数组（不要任何解释文字），每项："
            '{"type":"错误类型","wrong":"原文错误片段","fix":"修改后片段","why":"中文讲解(不超过40字)"}。'
            "若无错误返回 []。")},
        {"role": "user", "content": sentence},
    ]
