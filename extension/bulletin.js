/*
 * 臺南市教育公告系統（bulletin.tn.edu.tw）：公告內容頁右下角加「📤 帶到校網」。
 * 讀取標題、說明、公告期間與附件，交給 background.js 打開校網「新增公告」頁，由 panel.js 填好。
 * 簽收、瀏覽人數、受文單位、公告人與分機都不帶；全程只在本機處理，也不會按「簽收」。
 */
(function () {
  'use strict';
  // 登入後的公告頁網址可能不同，所以看頁面內容判斷，不看網址；列印頁不加按鈕
  if (window.__gwBulletin || /\/Print\.aspx$/i.test(location.pathname)) return;
  const MAX_TOTAL = 40 * 1024 * 1024; // 擴充功能內部一次能傳的大小有限

  function read() {
    const cells = [...document.querySelectorAll('td')].filter((td) => !td.querySelector('td'));
    const find = (re) => cells.find((td) => re.test(td.textContent.trim()));
    const val = (re) => { const c = find(re); return c ? c.textContent.trim().replace(re, '').replace(/\s+/g, ' ').trim() : ''; };
    const titleCell = find(/^標題\s*[:：]/);
    const row = titleCell && titleCell.closest('tr');
    // 內文是標題的下一列；裡面可能有表格，所以不從 cells 找
    const bodyCell = row && row.nextElementSibling && row.nextElementSibling.querySelector('td');
    if (!bodyCell || !find(/^公告單位\s*[:：]/) || !find(/^公告期間\s*[:：]/)) return null;
    const body = bodyCell.cloneNode(true);
    [...body.querySelectorAll('span')].filter((s) => /^\s*瀏覽人數\s*[:：]\s*\d*\s*$/.test(s.textContent)).forEach((s) => s.remove());
    const fileCell = find(/^附件\s*[:：]/);
    const files = fileCell ? [...fileCell.querySelectorAll('a')].filter((a) => a.textContent.trim()) : [];
    const rule = [...document.querySelectorAll('#gv_BrowserRule tr')].map((tr) => [...tr.cells].map((c) => c.textContent.trim())).find((c) => c[0] === '一般民眾');
    const isOpen = (v) => /^[OoＯ○◯vV✓]$/.test(v || '');
    return {
      title: val(/^標題\s*[:：]/),
      text: globalThis.GongwenParser.domToText(body),
      unit: val(/^公告單位\s*[:：]/),
      end: ((val(/^公告期間\s*[:：]/).split(/[~～]/)[1] || '').match(/\d{4}\/\d{1,2}\/\d{1,2}/) || [''])[0],
      posted: (val(/^發佈日\s*[:：]/).match(/\d{4}\/\d{1,2}\/\d{1,2}/) || [''])[0],
      no: ((document.querySelector('span[title="公告編號"]') || {}).textContent || '').trim(),
      files,
      rich: !!body.querySelector('table, img'),
      canView: rule ? isOpen(rule[1]) : null,
      canDownload: rule ? isOpen(rule[2]) : null,
    };
  }

  const toB64 = (buf) => {
    const u = new Uint8Array(buf);
    let s = '';
    for (let i = 0; i < u.length; i += 0x8000) s += String.fromCharCode.apply(null, u.subarray(i, i + 0x8000));
    return btoa(s);
  };
  // 附件是 ASP.NET 的回傳按鈕（__doPostBack）：送出同一張表單就會收到檔案，不會動到畫面
  async function download(a) {
    const raw = `${a.getAttribute('href') || ''} ${a.getAttribute('onclick') || ''}`;
    const post = raw.match(/(?:__doPostBack|WebForm_PostBackOptions)\(\s*["']([^"']+)["'](?:\s*,\s*["']([^"']*)["'])?/);
    let resp;
    if (post) {
      const form = a.closest('form') || document.forms[0];
      const data = new URLSearchParams();
      for (const [k, v] of new FormData(form)) if (typeof v === 'string') data.set(k, v);
      data.set('__EVENTTARGET', post[1]);
      data.set('__EVENTARGUMENT', post[2] || '');
      resp = await fetch(form.getAttribute('action') || location.href, { method: 'POST', body: data, credentials: 'same-origin' });
    } else if (/^https?:/i.test(a.href) && a.getAttribute('href') !== '#') {
      resp = await fetch(a.href, { credentials: 'same-origin' });
    } else throw new Error('沒有下載連結');
    const type = (resp.headers.get('content-type') || '').split(';')[0].trim();
    const name = a.textContent.trim();
    // 沒有下載權限時會回傳網頁，不能當成附件
    if (!resp.ok || (/html/i.test(type) && !/\.html?$/i.test(name))) throw new Error('沒有收到檔案');
    const buf = await resp.arrayBuffer();
    if (!buf.byteLength) throw new Error('檔案是空的');
    return { name, type: type || 'application/octet-stream', size: buf.byteLength, b64: toB64(buf) };
  }

  let info = null;
  function start() {
    info = read();
    if (!info || !info.title) return false;
    window.__gwBulletin = true;
    const host = document.createElement('div');
    host.id = 'gw-bulletin';
    document.body.appendChild(host);
    const root = host.attachShadow({ mode: 'open' });
    root.innerHTML = `<style>
      :host { all: initial; }
      .box { position: fixed; right: 20px; bottom: 20px; z-index: 2147483000; display: flex; flex-direction: column; align-items: flex-end; gap: 8px;
        font: 15px/1.6 "Microsoft JhengHei", "PingFang TC", "Noto Sans TC", sans-serif; }
      button { border: 0; border-radius: 999px; padding: 12px 18px; background: #2f6f3e; color: #fff; font: 700 16px/1.2 inherit; font-family: inherit; cursor: pointer; box-shadow: 0 6px 20px rgba(0,0,0,.25); }
      button:hover { background: #255a32; } button:disabled { background: #64748b; cursor: default; }
      .msg { max-width: min(360px, calc(100vw - 40px)); background: #fff8ee; color: #78350f; border: 2px solid #d97706; border-radius: 12px; padding: 10px 14px; white-space: pre-line; text-align: left; }
      .msg[hidden] { display: none; }
    </style><div class="box"><div class="msg" role="status" hidden></div><button type="button" title="打開校網「新增公告」並填好這則公告，由您檢查後自己儲存">📤 帶到校網</button></div>`;
    const btn = root.querySelector('button');
    const msg = root.querySelector('.msg');
    const say = (t) => { msg.textContent = t; msg.hidden = !t; };
    let confirmed = false;

    btn.addEventListener('click', async () => {
      if (btn.disabled) return;
      info = read() || info; // 畫面可能已換成另一則公告
      if (!confirmed && !(info.canView && info.canDownload)) {
        confirmed = true;
        const why = info.canView === null ? '讀不到這則公告的瀏覽規則'
          : info.canView ? '這則公告的附件不開放一般民眾下載' : '這則公告不開放一般民眾瀏覽';
        say(`⚠ ${why}，可能不適合放上校網。\n確定可以公開，再按一次「仍要帶到校網」。`);
        btn.textContent = '仍要帶到校網';
        return;
      }
      btn.disabled = true;
      try {
        const files = [];
        const failed = [];
        let total = 0;
        for (const [i, a] of info.files.entries()) {
          btn.textContent = `下載附件 ${i + 1}/${info.files.length}…`;
          try {
            const f = await download(a);
            if (total + f.size > MAX_TOTAL) throw new Error('檔案太大');
            total += f.size;
            files.push({ name: f.name, type: f.type, b64: f.b64 });
          } catch (e) { failed.push(a.textContent.trim()); }
        }
        btn.textContent = '打開校網中…';
        const { title, text, unit, end, posted, no, rich } = info;
        const res = await chrome.runtime.sendMessage({
          type: 'GW_HANDOFF', action: 'post', files,
          meta: { source: 'bulletin', subject: title, text, unit, end, date: posted, docNo: no, failed, rich },
        });
        if (!res || !res.ok) throw new Error((res && res.error) || '擴充功能沒有回應');
        say(failed.length ? `已打開校網。這些附件沒有下載成功，請自己下載後拖進校網的面板：\n${failed.join('\n')}` : '');
      } catch (e) {
        const dead = !(chrome.runtime && chrome.runtime.id);
        say(dead ? '小幫手剛更新過，請重新整理這一頁再按一次。' : `沒有成功：${(e && e.message) || e}`);
      }
      btn.disabled = false;
      btn.textContent = '📤 帶到校網';
    });
    return true;
  }
  // 有些畫面是載入後才顯示公告，最多等 20 秒
  if (!start()) {
    let left = 20;
    const timer = setInterval(() => { if (start() || --left <= 0) clearInterval(timer); }, 1000);
  }
})();
