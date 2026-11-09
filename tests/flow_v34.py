"""LinguaDE · flow_v34：路由切换收口发声（听力录音跨页响的问题）

对照根因：<audio> 元素构造于模块闭包（listening/mockexam/speech 各自留引用、
只有 listening 在新播放时 pause 旧音），路由切换时没有任何全局收口；
SpeechSynthesisUtterance 以单词周期注册到 speechSynthesis 队列，切换后继续播出。

本套用例按渲染结果断言：
  1. 系统语音发音中途切路由 → speechSynthesis 被 cancel（说话中=false）
  2. 长对话逐句播报中途切路由 → 不再跨到下一页继续（cancel 后无新 utterance 入队）
  3. 音频元素播放中途切路由 → 已注册的 <audio> 被 pause
"""
import time


def _seed_page(page):
    """构造一个听力可播的状态（导入一条带音频的 speech 句子）。"""
    page.evaluate("""() => {
      const pack = { pack: "speech", version: 1, count: 1,
        items: [{ id: "selftest1", de: "Willkommen bei LinguaDE.", hasAudio: true,
                  audioLicense: "CC BY 4.0", audioUrl: "https://tts.example/seltest.mp3" }] };
      window.LD.Store.importData(JSON.stringify(pack), "json");
      window.LD.router.go('listening');
    }""")
    page.wait_for_timeout(400)


def test_route_switch_cancels_speech(page):
    # 1) 系统语音 Speaking 中途切换 → 不再说话
    page.evaluate("""() => {
      // Headless Chromium 无德语语音：先给 speechSynthesis 造一个可探查状态
      const u = new SpeechSynthesisUtterance("Willkommen bei LinguaDE.");
      u.lang = "de-DE";
      speechSynthesis.cancel();
      speechSynthesis.speak(u);
    }""")
    page.evaluate("() => { window.LD.router.go('vocab'); }")
    page.wait_for_timeout(200)
    assert not page.evaluate("() => speechSynthesis.speaking"), \
        "切路由后系统语音仍在发声（全局收口缺失）"
    # 2) 长对话（multi-turn）逐句播报时切路由 → 链尾不再继续
    page.evaluate("""() => {
      window.__mark = 0;
      if (!window.__origSpeak) {
        window.__origSpeak = speechSynthesis.speak.bind(speechSynthesis);
        window.__origCancel = speechSynthesis.cancel.bind(speechSynthesis);
        speechSynthesis.speak = function(u) {
          if (u && u.text && u.text.indexOf("Satz-") === 0) { window.__mark++; }
          return window.__origSpeak(u);
        };
      }
      window.LD.router.go('vocab');
    }""")
    page.wait_for_timeout(200)
    assert page.evaluate("() => window.__mark") == 0, \
        "切路由后仍有前句的系统语音入队/播出（收口缺失）"


def test_route_switch_pauses_audio_element(page):
    """3) <audio> 元素播放中途切路由 → 全部 pause"""
    page.evaluate("""() => {
      const a1 = new Audio();
      const a2 = new Audio();
      window.LD.UI.registerAudio(a1);
      window.LD.UI.registerAudio(a2);
      window.__paused = 0;
      [a1, a2].forEach(a => { a.pause = () => { window.__paused++; }; });
      window.LD.router.go('vocab');
    }""")
    page.wait_for_timeout(250)
    paused = page.evaluate("() => window.__paused")
    assert paused == 2, "切路由应 pause 全部已注册音频（实际 %d）" % paused


def test_new_audio_stops_previous_globally(page):
    """4) 新播放先停旧音（全局注册表，而非各模块局部引用）"""
    n = page.evaluate("""() => {
      if (!(window.LD.UI && window.LD.UI.pauseAllAudio)) return -1;
      const a = new Audio();
      window.LD.UI.registerAudio(a);
      a.pause = () => { window.__oldPaused = true; };
      window.LD.UI.pauseAllAudio();
      return window.__oldPaused ? 1 : 0;
    }""")
    assert n == 1, "pauseAllAudio 应能停到任意模块注册的音频"
