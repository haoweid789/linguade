"""Pydantic 请求 / 响应模型"""
from typing import Optional

from pydantic import BaseModel, Field


class SyncPayload(BaseModel):
    open_id: str = Field(min_length=6, max_length=64)
    profile: dict = {}
    ability: dict = {}
    log: list[dict] = []
    snapshot: dict = {}   # 全量学习快照（前端剔除凭据后上传，供跨设备恢复）
    base_revision: str = Field(default="", max_length=100)


class ChatTurn(BaseModel):
    open_id: str
    scene_id: str = "aps"
    history: list[dict] = []
    text: str = Field(min_length=1, max_length=2000)
    persona: str = ""            # 对话室人设：strict / buddy / slow / travel（可选）


class TranslateReq(BaseModel):
    text: str = Field(min_length=1, max_length=500)


class CorrectReq(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


class AnswerIn(BaseModel):
    open_id: str
    module: str
    item: str = ""
    ok: bool
    ms: int = 0
    detail: dict = {}


class InterviewEvalReq(BaseModel):
    open_id: str
    items: list[dict]  # [{q, a}]


class WritingGradeReq(BaseModel):
    """写作语义批改（管理员在服务端统一配置模型，学员调用时无需自带 Key）"""
    task_title: str = Field(max_length=200, default="")
    task_prompt: str = Field(max_length=4000, default="")
    points: list[str] = []
    text: str = Field(min_length=1, max_length=6000)


class GenerateReq(BaseModel):
    """应用内学习材料生成（讲解 / 阅读 / 词汇）：管理员在服务端统一配置模型。"""
    task: str = Field(default="aigen", max_length=40)
    system: str = Field(default="", max_length=6000)
    user: str = Field(min_length=1, max_length=12000)
    temperature: float = Field(default=0.7, ge=0, le=1.5)


class PhonemeAssessReq(BaseModel):
    """音素级发音评估（3.7.0 可选通道）：默认 rule，配好后走 acoustic"""
    open_id: str = Field(min_length=6, max_length=64)
    ref: str = Field(min_length=1, max_length=2000)
    hyp: str = Field(min_length=1, max_length=2000)
    meta: dict = {}


class KTPredictReq(BaseModel):
    """知识追踪预测（3.7.0 可选通道）：默认 bkt，配好后走 dkt"""
    open_id: str = Field(min_length=6, max_length=64)
    skill: str = Field(min_length=1, max_length=120)
    history: list[dict] = []   # [{ok: bool}, ...]


class RoundSyncIn(BaseModel):
    """单词轮次进度（2026-11-18）：按 open_id + module + round_id upsert。"""
    open_id: str = Field(min_length=6, max_length=64)
    round_id: str = Field(min_length=1, max_length=40)
    module: str = Field(default="vocab", max_length=24)
    payload: dict = {}
