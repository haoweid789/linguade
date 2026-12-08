"""录音署名与许可：以「录音本身」为准，而不是句子文本的作者。

背景（2026-12-07 核查）：tools/fetch_audio.py 早期取的是 Tatoeba 句子接口的
owner / license 字段，那是**句子文本**的作者与许可；而 mp3 是另一位贡献者朗读的，
许可也按录音单独授权。结果 80 段录音的 audioBy / audioLicense 全错，其中 49 段
实际是 CC BY-NC 4.0。

本模块是唯一真源：
  - 朗读者：mp3 自带 ID3 TPE1 标签（Tatoeba 用 TPE1 记录录音者主页）
  - 许可：SPEAKER_LICENSE 映射，逐人从 Tatoeba 贡献者「Audio contributed by <user>」页核实
    （2026-12-07 实查，见每项 evidence）
  - 出处：Tatoeba 句子页 https://tatoeba.org/en/sentences/show/<id>

任何写 content-pack-audio.json 的脚本都必须经过 attribution()，不要再用句子接口的 owner/license。
"""
import re

# 贡献者 → 录音许可（Tatoeba 贡献者音频页；已核实日期 2026-12-07）
SPEAKER_LICENSE = {
    "gretelen": {"name": "Imke Heidler", "license": "CC BY-NC 4.0",
                 "evidence": "https://tatoeba.org/en/audio/of/gretelen"},
    "driini": {"name": "driini", "license": "CC BY-NC 4.0",
               "evidence": "https://tatoeba.org/en/audio/of/driini"},
    "moskytoo": {"name": "moskytoo", "license": "CC BY-NC 4.0",
                 "evidence": "https://tatoeba.org/en/audio/of/moskytoo"},
    "yeti": {"name": "Miguel Burghardt", "license": "CC BY 4.0",
             "evidence": "https://tatoeba.org/en/audio/of/yeti"},
    "MisterTrouser": {"name": "MisterTrouser", "license": "CC BY 4.0",
                      "evidence": "https://tatoeba.org/en/audio/of/MisterTrouser"},
}

_PROFILE = re.compile(r"tatoeba\.org/user/profile/([A-Za-z0-9_]+)")


def read_id3_tpe1(path):
    """读 mp3 开头的 ID3v2 TPE1（录音者）。读不到返回空串，不猜。"""
    try:
        raw = open(path, "rb").read(8192)
    except OSError:
        return ""
    if raw[:3] != b"ID3":
        return ""
    ver = raw[3]
    size = ((raw[6] & 0x7F) << 21) | ((raw[7] & 0x7F) << 14) | ((raw[8] & 0x7F) << 7) | (raw[9] & 0x7F)
    pos = 10
    while pos + 10 < min(len(raw), 10 + size):
        fid = raw[pos:pos + 4].decode("latin1")
        if not fid.strip("\x00"):
            break
        if ver == 4:
            fsz = ((raw[pos + 4] & 0x7F) << 21) | ((raw[pos + 5] & 0x7F) << 14) | ((raw[pos + 6] & 0x7F) << 7) | (raw[pos + 7] & 0x7F)
        else:
            fsz = int.from_bytes(raw[pos + 4:pos + 8], "big")
        data = raw[pos + 10:pos + 10 + fsz]
        if fid == "TPE1" and data:
            enc = data[0]
            body = data[1:]
            for codec in (("utf-8" if enc == 3 else "latin1"), "utf-8", "latin1"):
                try:
                    return body.decode(codec).strip("\x00").strip()
                except (UnicodeDecodeError, LookupError):
                    continue
        pos += 10 + fsz
    return ""


def speaker_of(tpe1):
    """从 TPE1（形如 'Miguel Burghardt (tatoeba.org/user/profile/yeti)'）取贡献者用户名。"""
    tpe1 = (tpe1 or "").strip()
    m = _PROFILE.search(tpe1)
    return m.group(1) if m else ""


def attribution(sentence_id, mp3_path):
    """返回该录音的署名与许可；核实不到时抛错（绝不写一个看起来对的假署名）。"""
    user = speaker_of(read_id3_tpe1(mp3_path))
    if not user:
        raise SystemExit("录音 %s 的 ID3 里没有朗读者信息，先人工核实" % sentence_id)
    info = SPEAKER_LICENSE.get(user)
    if not info:
        raise SystemExit("录音 %s 的朗读者 %s 不在核实的许可表里，先在 Tatoeba 贡献者页核实并登记" % (sentence_id, user))
    return {
        "audioBy": info["name"],
        "audioByUser": user,
        "audioLicense": info["license"],
        "audioLicenseEvidence": info["evidence"],
        "nonCommercial": info["license"].endswith("NC 4.0"),
        "audioSourceUrl": "https://tatoeba.org/en/sentences/show/%s" % sentence_id,
    }
