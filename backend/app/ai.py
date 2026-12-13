"""AI 相关路由：语法纠错 / 场景对话 / 语音转写 / 面试评估
全部支持「无 LLM 配置」时返回 501 + 明确提示，由前端本地规则引擎兜底。"""
import hashlib
import json

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.responses import JSONResponse, StreamingResponse

from . import cache, llm, asr
from .config import settings
from .schemas import ChatTurn, CorrectReq, GenerateReq, InterviewEvalReq, TranslateReq, WritingGradeReq
from .errors import http_detail, public_detail
from .quotas import ai_quota_guard


router = APIRouter(prefix="/api/ai", tags=["ai"], dependencies=[Depends(ai_quota_guard)])

# 语音上传上限（2026-11-18）：前端最长录音约 30 秒，20 MB 足够留余量
MAX_AUDIO_BYTES = 20 * 1024 * 1024

# 写作语义批改系统提示词：与前端 src/modules/writing.js 的直连提示词保持一致，
# 保证「管理员服务端配置」与「浏览器直连」两条通道返回同一结构、同一判分口径。
WRITING_SYS_PROMPT = (
    "你是 Telc/TestDaF 德语写作阅卷专家，做语义级批改（不是关键词计数）。严格按 JSON 输出，不要输出其它内容：\n"
    "{\n"
    ' "pointVerdicts":[{"point":"要点原文","verdict":"done|partial|missing","evidence":"支撑该判定的德语原句(没有则空)","reason":"中文理由(为何判定 done/partial/missing)"}],\n'
    ' "sentenceNotes":[{"sentence":"问题句原文","note":"中文语义/地道性/搭配/时态批注","better":"更地道的德语表达(可选)"}],\n'
    ' "argument":{"depth":"论证深度中文评","evidence":"例证是否相关中文评","logic":"逻辑是否连贯中文评"},\n'
    ' "cefr":"A1|A2|B1|B2|C1|C2","cefrReason":"中文：为何是这个语义等级",\n'
    ' "strengths":["中文短语"],"advice":["中文建议"],"rewrite":"针对最弱段落的德语改写示范"\n'
    "}\n"
    "要求：pointVerdicts 必须覆盖题目给出的每个评分要点；只判断语义是否完成，不要因出现某个词就判 done；"
    "否定/跑题/自相矛盾要判 partial 或 missing。"
)

# AIGen（讲解 / 阅读 / 词汇）服务端生成：任务白名单 + 固定前缀，避免把接口当通用模型代理
GEN_TASKS = ("grammar-explain", "reading-generate", "vocab-generate", "aigen")
GEN_SYS_PREFIX = "你在灵光 Lingguang 德语学习应用内生成学习材料；只输出用户要求的 JSON，不输出其它内容。"


@router.post("/ping")
async def ping():
    """兼容已缓存前端与外部巡检：真实调用一次模型，不返回密钥。"""
    return await llm.test_connection()


@router.post("/correct")
async def correct(req: CorrectReq):
    """德语句法纠错：LLM 为主、规则为辅的其中「主」通道"""
    if not settings.llm_base_url:
        return JSONResponse({"source": "none", "issues": [],
                             "message": "后端未配置大模型，前端将使用本地规则引擎"})
    key = "corr:" + hashlib.sha1(req.text.encode()).hexdigest()[:16]
    hit = await cache.get(key)
    if hit is not None:
        return hit
    try:
        txt = await llm.chat(llm.grammar_prompt(req.text), temperature=0.2)
        issues = _safe_json(txt)
        out = {"source": "llm", "issues": issues if isinstance(issues, list) else []}
        await cache.set(key, out, 3600)
        return out
    except Exception as e:  # LLM 故障时降级
        return JSONResponse({"source": "fallback", "issues": [], "message": public_detail(e, "大模型调用失败，已回落本地规则")},
                            status_code=200)


@router.post("/translate")
async def translate(req: TranslateReq):
    """对话室中文输入：中文 → 自然德语。无模型时明确 501，由前端提示，不伪造译文。"""
    if not settings.llm_base_url:
        raise HTTPException(501, "后端未配置大模型，中文翻译不可用；请在前端配置直连大模型")
    key = "tr:" + hashlib.sha1(req.text.encode()).hexdigest()[:16]
    hit = await cache.get(key)
    if hit is not None:
        return hit
    sys_prompt = ("你是面向中国德语学习者的翻译引擎。把用户的中文翻译成自然、口语化的德语，"
                  "只输出德语译文，不要解释、不要加引号或代码块。若原文已是德语则原样返回；不要编造原文没有的信息。")
    try:
        txt = await llm.chat([{"role": "system", "content": sys_prompt},
                              {"role": "user", "content": req.text}], temperature=0.2)
        out = {"text": (txt or "").strip()}
        if not out["text"]:
            raise RuntimeError("模型未返回译文")
        await cache.set(key, out, 86400)
        return out
    except Exception as e:
        raise HTTPException(*http_detail(e, "翻译失败", 502))


@router.post("/chat")
async def chat(turn: ChatTurn):
    if not settings.llm_base_url:
        raise HTTPException(501, "后端未配置大模型，请在前端使用本地对话引擎")
    sys_prompt = _compose_prompt(turn.scene_id, turn.persona)
    # M12：客户端可伪造 system/assistant 消息做提示注入。只放行 user/assistant 的 content。
    safe_history = [{"role": h["role"], "content": str(h.get("content", ""))[:4000]}
                    for h in (turn.history or [])[-8:]
                    if isinstance(h, dict) and h.get("role") in ("user", "assistant")]
    messages = [{"role": "system", "content": sys_prompt}] + safe_history + \
               [{"role": "user", "content": turn.text}]
    try:
        txt = await llm.chat(messages, temperature=0.8,
                             cache_key=None)
        return {"reply": txt}
    except Exception as e:
        raise HTTPException(*http_detail(e, "大模型调用失败", 502))


@router.post("/chat/stream")
async def chat_stream(turn: ChatTurn):
    """场景对话（SSE 流式）：逐块返回 {"delta": "..."}，以 [DONE] 结束"""
    if not settings.llm_base_url:
        raise HTTPException(501, "后端未配置大模型，请在前端使用本地对话引擎")
    sys_prompt = _compose_prompt(turn.scene_id, turn.persona)
    safe_history = [{"role": h["role"], "content": str(h.get("content", ""))[:4000]}
                    for h in (turn.history or [])[-8:]
                    if isinstance(h, dict) and h.get("role") in ("user", "assistant")]
    messages = [{"role": "system", "content": sys_prompt}] + safe_history + \
               [{"role": "user", "content": turn.text}]

    async def gen():
        try:
            async for chunk in llm.chat_stream(messages, temperature=0.8):
                yield "data: " + json.dumps({"delta": chunk}, ensure_ascii=False) + "\n\n"
        except Exception as e:  # 流中断时把错误也作为一条事件送出，前端据此降级
            yield "data: " + json.dumps({"error": public_detail(e, "对话中断")},
                                        ensure_ascii=False) + "\n\n"
        yield "data: [DONE]\n\n"

    return StreamingResponse(gen(), media_type="text/event-stream")


@router.post("/speech/transcribe")
async def speech_transcribe(file: UploadFile = File(...)):
    """Whisper 转写（昇腾部署）。返回文本后由前端完成三维评分。"""
    # 2026-11-18 修复 H2：语音上传此前完全没有大小上限，且随后还会 base64（再放大 4/3）。
    data = await file.read(MAX_AUDIO_BYTES + 1)
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(413, "音频过大（%.1f MB），请分段上传"
                            % (len(data) / 1048576.0))
    try:
        out = await asr.transcribe(data, fmt=(file.filename or "a.webm").split(".")[-1])
        return out
    except RuntimeError as e:
        raise HTTPException(501, str(e))


@router.post("/interview/evaluate")
async def interview_evaluate(req: InterviewEvalReq):
    if not settings.llm_base_url:
        raise HTTPException(501, "后端未配置大模型，请在前端使用本地评估引擎")
    sys_prompt = (
        "你是 APS 审核与德国高校面试评估专家。依据问答记录输出严格 JSON："
        '{"total":0-100,"vocab":分数,"grammar":分数,"logic":分数,"delivery":分数,'
        '"strengths":["中文短语"],"risks":["中文短语"],"advice":["中文建议"],'
        '"rewrite":"针对最弱一题的德语改写示范"}，不要输出 JSON 以外内容。')
    body = "\n\n".join(f"Q{i+1}: {it.get('q','')}\nA{i+1}: {it.get('a','')}"
                       for i, it in enumerate(req.items))
    try:
        txt = await llm.chat([{"role": "system", "content": sys_prompt},
                              {"role": "user", "content": body}], temperature=0.3)
        parsed = _safe_json(txt)
        return parsed if isinstance(parsed, dict) else {"total": 0}
    except Exception as e:
        raise HTTPException(*http_detail(e, "面试评估失败", 502))


@router.post("/generate")
async def generate(req: GenerateReq):
    """应用内学习材料生成（讲解 / 阅读 / 词汇）：用管理员在服务端配置的文本大模型。

    只接受应用内生成任务；未配置模型时 501，由前端回落浏览器直连或本地规则。
    """
    if not settings.llm_base_url:
        raise HTTPException(501, "后端未配置大模型，请在设置中配置或使用本地规则")
    if req.task not in GEN_TASKS:
        raise HTTPException(400, "不支持的任务类型")
    sys_prompt = GEN_SYS_PREFIX + (("\n" + req.system.strip()) if req.system.strip() else "")
    messages = [{"role": "system", "content": sys_prompt},
                {"role": "user", "content": req.user}]
    try:
        txt = await llm.chat(messages, temperature=req.temperature, cache_key=None, timeout=90, max_tokens=4000)
        if not (txt and txt.strip()):
            raise RuntimeError("模型未返回内容")
        return {"text": txt.strip(), "source": "llm", "task": req.task}
    except Exception as e:
        raise HTTPException(*http_detail(e, "生成失败", 502))


@router.post("/writing/grade")
async def writing_grade(req: WritingGradeReq):
    """写作语义批改：用管理员在服务端配置的文本大模型统一出语义判定/批注/论证/CEFR。

    与前端直连同一套提示词与返回结构；分数仍由前端本地上限兜底。
    无模型时 501，由前端回落浏览器直连或本地规则。
    """
    if not settings.llm_base_url:
        raise HTTPException(501, "后端未配置大模型，请使用本地规则评分或直连大模型")
    key = "wg:" + hashlib.sha1(
        (req.task_title + "|" + "、".join(req.points) + "|" + req.text).encode()).hexdigest()[:16]
    hit = await cache.get(key)
    if hit is not None:
        return hit
    body = ("题目：%s\n要求：%s\n评分要点：%s\n\n学生作文：\n%s"
            % (req.task_title, req.task_prompt, "、".join(req.points), req.text))
    try:
        txt = await llm.chat(
            [{"role": "system", "content": WRITING_SYS_PROMPT},
             {"role": "user", "content": body}], temperature=0.3,
            cache_key=None)
        parsed = _safe_json(txt)
        if not isinstance(parsed, dict):
            raise RuntimeError("模型未返回可解析的 JSON")
        await cache.set(key, parsed, 3600)
        return parsed
    except Exception as e:
        raise HTTPException(*http_detail(e, "写作语义评分失败", 502))


def _safe_json(txt: str):
    s = txt.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    l, b = s.find("["), s.find("{")
    start = l if (l >= 0 and (b < 0 or l < b)) else b
    if start < 0:
        return None
    open_c = s[start]
    close_c = "]" if open_c == "[" else "}"
    end = s.rfind(close_c)
    try:
        return json.loads(s[start:end + 1])
    except json.JSONDecodeError:
        return None


SCENE_PROMPTS = {
    "aps": "你是德国 APS 审核官，用德语向中国理工科学生提问。每次只问一个问题，难度 B1；对学生回答中的语法错误，先给出正确说法再用中文解释。回答格式：德语回复 --- 中文点评。",
    "zulassung": "你是德国大学语言中心教师，用德语进行入学口试（A2–B1），语速慢、句子短，并温和纠正学生的语法错误。格式：德语回复 --- 中文点评。",
    "uni": "你是大学秘书处工作人员，用语正式（Sie），帮助学生办理注册、选课与考试咨询。格式：德语回复 --- 中文点评。",
    "wohnung": "你是德国房东，用日常德语介绍房源、谈租金与合同。格式：德语回复 --- 中文点评。",
    "campus": "你是德国大学生，用非正式德语（du）与新同学聊天，口语化。格式：德语回复 --- 中文点评。",
}

# 对话室人设：与前端 src/modules/chat.js 的 PERSONAS 一一对应，作为场景提示词的风格叠加
PERSONA_PROMPTS = {
    "strict": "人设：严谨外教。用 Sie 正式称呼，语法有错先纠正再继续，每次只问一个问题，难度 B1–B2。",
    "buddy": "人设：日常语伴。用 du 非正式称呼，像朋友一样闲聊，句子短、口语化，顺便温和指出明显错误。",
    "slow": "人设：慢速入门。只用 A1–A2 的短句，一次一个信息点，语速慢；先给正确说法，再用中文解释关键词。",
    "travel": "人设：旅行德语。围绕问路、点餐、住宿、交通等真实旅行情境，给出可直接使用的实用表达。",
}


def _compose_prompt(scene_id: str, persona: str = "") -> str:
    base = SCENE_PROMPTS.get(scene_id, SCENE_PROMPTS["aps"])
    extra = PERSONA_PROMPTS.get((persona or "").strip(), "")
    return base + ("\n" + extra if extra else "")
