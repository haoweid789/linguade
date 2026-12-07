"""统一对外错误文案（2026-11-18 修复 M8）。

背景：多处 `except Exception as e: raise HTTPException(502, str(e))` 会把上游 URL、
查询串（可能带 token）与内部异常文本原样回显给客户端，攻击者可据此探测内网拓扑。
此模块把"给用户看的文案"与"给日志看的细节"分离：响应里只留固定短语 + 短关联 ID，
完整细节写进服务端日志，运维可按 ID 反查。
"""
import logging
import uuid

log = logging.getLogger("lingguang.error")

# 异常文本里出现的这些词说明是"我们自己抛的 RuntimeError"，对用户有意义的保留原文
_KEEP_MARKERS = ("未配置", "未启用", "超过", "过大", "过长", "不可用", "请设置", "请压缩", "请分段")


def public_detail(e: Exception, fallback: str) -> str:
    """返回可安全下发的 detail。

    - 我们自己抛的 RuntimeError（带中文业务短语）→ 保留原文，便于用户理解；
    - 其他异常（httpx 的 URL、OpenSSL、数据库等）→ 固定文案 + 关联 ID。
    完整异常文本始终写服务端日志。
    """
    text = str(e) or e.__class__.__name__
    log.warning("%s | %s: %s", fallback, e.__class__.__name__, text)
    if any(m in text for m in _KEEP_MARKERS):
        return text
    ref = uuid.uuid4().hex[:8]
    return "%s（错误编号 %s，详情见服务端日志）" % (fallback, ref)


def http_detail(e: Exception, fallback: str, status: int = 502):
    """返回 (status, detail)，供 raise HTTPException(*http_detail(e, "…")) 使用。"""
    return status, public_detail(e, fallback)