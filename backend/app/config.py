"""Lingguang 后端配置
通过环境变量切换华为云资源：
  DATABASE_URL = postgresql+asyncpg://user:pass@rds-host:5432/lingguang   # 华为云 RDS
  REDIS_URL    = redis://:pass@redis-host:6379/0                        # 华为云 Redis
  LLM_BASE_URL / LLM_API_KEY / LLM_MODEL                               # 文本大模型（OpenAI 兼容，含华为云 MaaS）
  VISION_BASE_URL / VISION_API_KEY / VISION_MODEL                      # 视觉模型（图片识别，需支持 image_url）
  VISION_API_STYLE / VISION_API_VERSION                                # 视觉接口类型与 Azure 版本
  ASR_BASE_URL = http://<昇腾推理服务>/v1/asr                           # Whisper 推理服务
  ASR_API_KEY                                                            # 自建服务的可选访问 Key
  OCR_BASE_URL / OCR_PROJECT_ID / OCR_AK / OCR_SK                       # 华为云 OCR（可选）
  TTS_CHANNEL = off / siliconflow / hwcloud                             # 发音合成（可选）
  SILICONFLOW_API_KEY / SILICONFLOW_TTS_MODEL / SILICONFLOW_TTS_VOICE   # 语言 API Key 通道（德语可用）
  TTS_SIS_ENDPOINT / TTS_SIS_PROPERTY                                   # 华为云 SIS（AK/SK 复用 OCR 的）
"""
from pydantic_settings import BaseSettings

import os

# 兼容旧品牌环境变量：LINGUA DE_* → LINGUANG_*（新变量优先；上线迁移期保留）
_OLD_ENV_PREFIX = "LINGUA" + "DE_"
_NEW_ENV_PREFIX = "LINGUANG_"
for _k, _v in list(os.environ.items()):
    if _k.startswith(_OLD_ENV_PREFIX):
        _nk = _NEW_ENV_PREFIX + _k[len(_OLD_ENV_PREFIX):]
        if _nk not in os.environ:
            os.environ[_nk] = _v


class Settings(BaseSettings):
    app_name: str = "Lingguang API"
    # 数据层：默认本地 SQLite，生产切换 RDS for PostgreSQL
    database_url: str = "sqlite+aiosqlite:///./lingguang.db"
    # 缓存层：默认关闭，配置后走华为云 Redis
    redis_url: str = ""
    # 文本大模型（对话 / 纠错 / 面试 / 翻译）
    llm_base_url: str = ""
    llm_api_key: str = ""
    llm_model: str = "gpt-4o-mini"
    # 接口类型：openai（Bearer，自动补 /chat/completions）/ azure（api-key + deployment + api-version）/ custom（完整地址原样请求）
    llm_api_style: str = "openai"
    llm_api_version: str = "2024-02-15-preview"
    # 视觉模型（图片识别 / 拍照批改专用，2026-11-22 新增）。
    # 与 llm_* 分开的原因：文本模型（deepseek-chat 等）不接受 image_url，混用会让拍照批改必然失败，
    # 而错误只提示「未配置视觉大模型」，用户无法分辨是没配还是模型不支持图片。
    # 留空 = 回落到 llm_*（既有部署零改动可用）。
    vision_base_url: str = ""
    vision_api_key: str = ""
    vision_model: str = ""
    vision_api_style: str = "openai"
    vision_api_version: str = "2024-02-15-preview"
    # 语音：自建 Whisper 推理服务（德语唯一可用通道）；访问 Key 可选
    asr_base_url: str = ""
    asr_api_key: str = ""
    # 本机离线 ASR 兜底：Vosk 德语模型目录（Compose 挂载 /models/vosk-de）。
    # 未配置 asr_base_url 时，后端直接在本机转写，避免浏览器 SpeechRecognition 依赖 Google 服务不可用。
    asr_local_model: str = ""
    # 华为云 OCR（手写识别，可选前置通道）：AK/SK + Project ID + 区域 Endpoint
    ocr_base_url: str = ""
    ocr_project_id: str = ""
    ocr_ak: str = ""
    ocr_sk: str = ""
    # OCR 通道总开关：0=默认走 MaaS 视觉；填好上面四项后改 1 即启用华为云 OCR
    ocr_enabled: bool = False
    # TTS 发音合成（可选通道）：off（默认，前端回落浏览器 TTS）/ siliconflow（语言 API Key，
    # 德语可用）/ hwcloud（SIS RunTts，复用 OCR 的账号级 AK/SK，官方音色表仅中英文）/
    # voxcpm（自建 vLLM-Omni / Nano-vLLM 的 OpenBMB VoxCPM2，零商业凭据；失败走 501）
    tts_channel: str = "off"
    siliconflow_base_url: str = "https://api.siliconflow.cn"
    siliconflow_api_key: str = ""
    siliconflow_tts_model: str = "heygen/heygen-voice-1-turbo"   # 免费至 2026-11-30，失效自动降级
    siliconflow_tts_voice: str = ""                              # HeyGen UUID voice_id；留空走 CosyVoice2
    tts_sis_endpoint: str = ""                                   # 如 https://sis-ext.cn-north-4.myhuaweicloud.com
    tts_sis_property: str = "chinese_xiaoyu_common"
    voxcpm_base_url: str = ""                                    # 如 http://127.0.0.1:8000（vllm serve --omni）
    voxcpm_api_key: str = ""                                     # 本地自建默认空；有鉴权网关才填
    voxcpm_model: str = "openbmb/VoxCPM2"
    voxcpm_voice: str = ""                                       # 留空走服务端默认音色
    # 音素评估通道（3.7.0 可选通道）：rule（默认，零依赖规则式 G2P）/ acoustic（外部声学服务）/ off
    phoneme_channel: str = "rule"
    phoneme_base_url: str = ""
    phoneme_timeout: int = 20
    # 知识追踪通道：bkt（默认，与前端 engine.js 同口径）/ dkt（外部深度模型服务）/ off
    kt_channel: str = "bkt"
    kt_base_url: str = ""
    kt_timeout: int = 20
    # 跨域（2026-11-18 修复 H1）：默认空 = 不启用 CORS。
    # 默认部署是 nginx 同源反代 /api，本就不需要 CORS；只有前后端分域部署时才需要显式配置。
    # 特殊值 "*" 会强制关闭 allow_credentials（通配 + 凭据 = 任意站点可读登录态数据）。
    cors_origins: str = ""
    # 账号体系：邀请码为空则关闭注册（只能登录已有账号）。
    # admin_user 自 2026-11-18 起**不再自动授予管理员**，仅作为"提示哪个用户名是管理员"，
    # 真正的管理员由 backend/scripts/create_admin.py 显式创建。
    invite_code: str = ""
    admin_user: str = ""
    session_days: int = 7
    # HTTPS 部署时置 1：会话 Cookie 带 Secure，浏览器不会在明文 HTTP 上发送
    cookie_secure: bool = False
    # 考试题目文本库目录（2026-11-20）：默认 backend/data/exam-text，挂卷时可覆盖
    exam_text_dir: str = ""
    # 可信反代网段（2026-11-18 修复 M6）：只有当 TCP 对端落在这个网段时，才信任
    # X-Real-IP / X-Forwarded-For。逗号分隔 CIDR；留空 = 一律不信任代理头（直连场景）。
    trusted_proxies: str = ""
    # 仅本地开发/e2e 显式开启；生产空库也不得匿名访问业务接口。
    allow_anonymous_sync: bool = False
    # 模型配额：按账号滚动 24 小时 / 每分钟；单进程内存计数
    ai_daily_limit: int = 200
    ai_minute_limit: int = 12

    class Config:
        env_file = ".env"
        env_prefix = "LINGUANG_"


settings = Settings()
