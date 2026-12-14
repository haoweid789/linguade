"""缓存层：华为云 Redis（未配置 REDIS_URL 时降级为进程内缓存，保证本地零依赖可跑）

2026-11-18 修复 H4：进程内降级缓存此前是无上限的普通 dict，过期键只在被再次 get 时删除。
没有 Redis 时，任何调用方都能靠不同 key 把它撑到 OOM（tts 还会把音频 base64 塞进去）。
现在改成 LRU + 条目数/字节数双上限，并允许调用方声明「这条太大，别进内存」。
"""
import json
import time
from collections import OrderedDict
from typing import Any, Optional

from .config import settings

try:
    import redis.asyncio as aioredis
except ImportError:
    aioredis = None

# 进程内缓存上限：条目数 + 总字节数（按 JSON 序列化后的长度估算）
MAX_ENTRIES = 5000
MAX_BYTES = 256 * 1024 * 1024        # 256 MiB
# 单条超过这个大小就不再进内存（音频 base64 属典型），只走 Redis
MAX_ENTRY_BYTES = 256 * 1024

_memory: "OrderedDict[str, tuple[float, str]]" = OrderedDict()
_mem_bytes = 0
_client = None

if settings.redis_url and aioredis:
    # 华为云 DCS Redis 5.0 不支持 RESP3 的 HELLO 握手，固定使用 RESP2。
    _client = aioredis.from_url(settings.redis_url, decode_responses=True, protocol=2)

TTL_DEFAULT = 600


def _evict_one() -> None:
    """逐出最旧的一条（LRU）。调用前已确认 _memory 非空。"""
    global _mem_bytes
    _, item = _memory.popitem(last=False)
    _mem_bytes -= len(item[1])


def _trim() -> None:
    """把内存缓存压回上限内：按 LRU 逐出。"""
    while _memory and (len(_memory) > MAX_ENTRIES or _mem_bytes > MAX_BYTES):
        _evict_one()


def _purge_expired() -> None:
    """顺手清掉已过期项（get/set 时调用，避免只在命中时才删）。"""
    global _mem_bytes
    now = time.time()
    dead = [k for k, v in _memory.items() if v[0] <= now]
    for k in dead:
        _, item = _memory.pop(k)
        _mem_bytes -= len(item)


async def get(key: str) -> Optional[Any]:
    global _mem_bytes
    if _client:
        try:
            v = await _client.get(key)
            return json.loads(v) if v else None
        except Exception:
            # 华为云 Redis 暂不可达时回落进程内缓存，避免业务请求 500
            pass
    item = _memory.get(key)
    if item and item[0] > time.time():
        _memory.move_to_end(key)          # LRU：命中即刷新
        return json.loads(item[1])
    if item:
        _memory.pop(key, None)
        _mem_bytes -= len(item[1])
    return None


async def set(key: str, value: Any, ttl: int = TTL_DEFAULT,
              max_entry_bytes: int = MAX_ENTRY_BYTES) -> None:
    """写入缓存。

    `max_entry_bytes`：单条超过该大小且 Redis 不可用时**不写内存**，直接放弃缓存。
    调用方（如 tts 的音频 base64）应显式传一个较小的值，避免大对象挤占内存。
    """
    global _mem_bytes
    payload = json.dumps(value, ensure_ascii=False)
    if _client:
        try:
            await _client.set(key, payload, ex=ttl)
            return
        except Exception:
            # 写入失败时继续写进程内缓存，保持与未配置 Redis 时一致的可用性
            pass
    if len(payload) > max_entry_bytes:
        # 没有 Redis 且单条太大：不缓存，功能不受影响
        return
    _purge_expired()
    if key in _memory:
        _mem_bytes -= len(_memory.pop(key)[1])
    _memory[key] = (time.time() + ttl, payload)
    _memory.move_to_end(key)
    _mem_bytes += len(payload)
    _trim()


async def delete(key: str) -> None:
    global _mem_bytes
    if _client:
        try:
            await _client.delete(key)
        except Exception:
            pass
    item = _memory.pop(key, None)
    if item:
        _mem_bytes -= len(item[1])


def stats() -> dict:
    """进程内缓存现状（供自检与管理面板使用）。"""
    return {
        "backend": "redis" if _client else "memory",
        "entries": len(_memory),
        "bytes": _mem_bytes,
        "max_entries": MAX_ENTRIES,
        "max_bytes": MAX_BYTES,
    }