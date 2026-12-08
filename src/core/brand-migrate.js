/* Lingguang · 品牌改名迁移（LinguaDE → Lingguang）
   把旧 localStorage / sessionStorage 里的 linguade.* 键复制到 lingguang.*。
   幂等：新键已存在则不覆盖；旧键保留一个版本用于回滚。
   必须在 store.js 之前加载，确保首次读取状态前完成复制。 */
(function () {
  const OLD = "linguade.";
  const NEW = "lingguang.";

  function copyStore(store) {
    try {
      const keys = [];
      for (let i = 0; i < store.length; i++) {
        const k = store.key(i);
        if (k && k.indexOf(OLD) === 0) keys.push(k);
      }
      keys.forEach(k => {
        const nk = NEW + k.slice(OLD.length);
        if (store.getItem(nk) == null) store.setItem(nk, store.getItem(k));
      });
    } catch (e) { /* 隐私模式/配额不足：store 读取端仍有旧键回退 */ }
  }

  copyStore(window.localStorage);
  copyStore(window.sessionStorage);

  window.LD = window.LD || {};
  window.LD.__brandMigrated = true;
})();
