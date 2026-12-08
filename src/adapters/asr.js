/* Lingguang · 语音转写适配层（LD.ASR）
 * 通道优先级（由模块自己选择）：
 *   1) 华为云/后端 Whisper 转写——需 http(s) 环境、可录音且已配置后端
 *   2) 浏览器 SpeechRecognition
 *   3) 本地录音回放 + 手动转写文本
 *   4) 手动录入
 * 注意：getUserMedia 在 file:// 下不可用；本地离线单文件版会退到浏览器识别或手动输入。
 */
(function () {
  const LD = (window.LD = window.LD || {});

  /* 后端转写必须 health 明确报 asr:true；只看「后端可达」会把未配置 ASR 的站点
     误报成「Whisper 已就绪」（用户录音后才拿到 501）。 */
  const backendReady = () => !!(LD.Backend && LD.Backend.ready()
    && LD.Backend.asrState && LD.Backend.asrState() === true);
  const mediaSupported = () => !!(navigator.mediaDevices && navigator.mediaDevices.getUserMedia && window.MediaRecorder);
  const secureContext = () => location.protocol !== "file:";
  const canCapture = () => mediaSupported() && secureContext();

  /* 本机直连转写（OpenAI 兼容 /audio/transcriptions）：设置里填了地址+Key 就能用，
     不依赖本站后端。Key 只存本机，导出与云同步都不带。 */
  const cfg = () => (window.LD.Store && LD.Store.s && LD.Store.s.cfg) || {};
  const directReady = () => {
    const c = cfg();
    return !!(c.asrBase && c.asrKey);
  };

  /* 是否可以录音转写：后端 Whisper 或本机直连，任一可用即可 */
  const canRecord = () => (backendReady() || directReady()) && mediaSupported() && secureContext();

  function pickMime() {
    const cands = ["audio/webm;codecs=opus", "audio/webm", "audio/ogg;codecs=opus", "audio/mp4"];
    if (!window.MediaRecorder || !MediaRecorder.isTypeSupported) return "";
    for (const c of cands) if (MediaRecorder.isTypeSupported(c)) return c;
    return "";
  }

  /* 打开麦克风并准备录制；返回句柄 { rec, stream, chunks, mime } */
  function createRecorder() {
    return navigator.mediaDevices.getUserMedia({ audio: true }).then(stream => {
      const mime = pickMime();
      const rec = new MediaRecorder(stream, mime ? { mimeType: mime } : undefined);
      const chunks = [];
      rec.ondataavailable = e => { if (e.data && e.data.size) chunks.push(e.data); };
      return { rec, stream, chunks, mime: rec.mimeType || mime || "audio/webm" };
    });
  }

  /* 本机直连转写：multipart POST {asrBase}/audio/transcriptions（OpenAI 兼容）。
     30s 超时；失败由调用方决定回退后端还是转手动。 */
  function transcribeDirect(blob, filename) {
    const c = cfg();
    const base = String(c.asrBase || "").replace(/\/+$/, "");
    const fd = new FormData();
    fd.append("file", blob, filename || "speech.webm");
    fd.append("model", c.asrModel || "whisper-1");
    fd.append("language", "de");
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), 30000);
    return fetch(base + "/audio/transcriptions", {
      method: "POST",
      headers: { Authorization: "Bearer " + c.asrKey },
      body: fd,
      signal: ctrl.signal
    }).then(r => {
      if (!r.ok) throw new Error("转写服务 HTTP " + r.status);
      return r.json();
    }).then(j => ({ text: String((j && j.text) || "").trim(), confidence: null, source: "asr-direct" }))
      .finally(() => clearTimeout(timer));
  }

  /* 停止录制并转写：本机直连优先，失败回退后端 Whisper；返回 { text, confidence, source } */
  function stopAndTranscribe(handle) {
    return stopCapture(handle).then(blob => {
      const mime = handle.mime || "audio/webm";
      const fmt = mime.indexOf("ogg") >= 0 ? "ogg" : mime.indexOf("mp4") >= 0 ? "mp4" : "webm";
      const name = "speech." + fmt;
      const viaBackend = () => LD.Backend.transcribe(blob, name)
        .then(j => ({ text: (j && j.text) || "", confidence: j && j.confidence, source: "asr" }));
      if (directReady()) {
        return transcribeDirect(blob, name)
          .catch(() => (backendReady() ? viaBackend() : Promise.reject(new Error("本机转写失败，且未配置后端 Whisper"))));
      }
      return viaBackend();
    });
  }

  /* 本地录音兜底：Firefox 等无浏览器 ASR 的环境仍可录音回放，识别文本由学习者手动填写。 */
  function stopCapture(handle) {
    return new Promise((resolve, reject) => {
      handle.rec.onstop = () => {
        handle.stream.getTracks().forEach(t => t.stop());
        resolve(new Blob(handle.chunks, { type: handle.mime || "audio/webm" }));
      };
      try { handle.rec.stop(); } catch (e) { reject(e); }
    });
  }

  LD.ASR = { canRecord, canCapture, createRecorder, stopCapture, stopAndTranscribe, transcribeDirect, directReady, backendReady, mediaSupported, secureContext, pickMime };
})();
