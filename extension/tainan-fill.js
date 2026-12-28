/*
 * 台南公文製作頁（EIC → docnet/Main2.aspx）的擬辦文字填入。
 * 依「抓欄位結構」的結果，有兩個可填的位置：
 *   memo：frame/CurrOpn.htm 的 <textarea id="txtMemo">（目前意見，一般文字框）
 *   doc ：jdocs2/jdoc.htm 的自製編輯器，由 <textarea id="input_elem"> 接收輸入（插在游標處；
 *         fillDraft 會先點一下「擬辦：」的冒號後面再填）
 * 不覆蓋原有內容。prepare 會按「檔號」「文件資訊」的確定與「傳送」，停在「傳送下一關」視窗；
 * 只有 send 會按「確定傳送並離開」，而且只用在 GW_IS_AUTO 的範本、收件者是老師設定或上次親自確認的那一位時。
 */
(function () {
  'use strict';
  if (window.top !== window || globalThis.GW_TN_FILL) return;
  const squash = (s) => String(s || '').replace(/[\s\u00a0\u200b\ufeff]+/g, '');
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));

  // 走訪同網站的框架；shown 表示這個框架與外層框架都看得到
  function frames(w = window, shown = true, out = []) {
    let d;
    try { d = w.document; if (!d.documentElement) return out; } catch (e) { return out; }
    out.push({ w, d, shown });
    for (let i = 0; i < w.frames.length; i += 1) {
      let ok = shown;
      try { const b = w.frames[i].frameElement.getBoundingClientRect(); ok = shown && b.width > 0 && b.height > 0; } catch (e) { continue; }
      frames(w.frames[i], ok, out);
    }
    return out;
  }
  const SPOT = { memo: [/\/frame\/CurrOpn\.htm$/i, '#txtMemo'], doc: [/\/jdocs2\/jdoc\.htm$/i, '#input_elem'] };
  function find(kind) {
    const [path, sel] = SPOT[kind];
    for (const { w, d, shown } of frames()) {
      if (!shown || !path.test(w.location.pathname)) continue;
      const el = d.querySelector(sel);
      if (!el || el.disabled || el.readOnly) continue;
      const b = el.getBoundingClientRect();
      if (b.width && b.height) return { w, d, el };
    }
    return null;
  }
  // 畫面上（含各框架）找得到這個文號才算確認是同一份公文
  function hasDocNo(no) {
    if (!no) return false;
    const re = new RegExp(`(^|\\D)${String(no).replace(/\D/g, '')}(\\D|$)`);
    return frames().some(({ d, shown }) => shown && d.body && re.test(d.body.innerText || ''));
  }
  function fillMemo(text) {
    const t = find('memo');
    if (!t) return { ok: false, msg: '還沒看到意見欄' };
    const old = t.el.value;
    if (old.includes(text)) return { ok: true, msg: '意見欄已經有這段文字，沒有重複填入' };
    const next = old.trim() ? `${old.replace(/\s+$/, '')}\n${text}` : text;
    if (t.el.maxLength > 0 && next.length > t.el.maxLength) return { ok: false, msg: `超過意見欄字數上限（${t.el.maxLength} 字），沒有填入` };
    t.el.focus();
    t.el.value = next;
    for (const n of ['input', 'keyup', 'change']) t.el.dispatchEvent(new t.w.Event(n, { bubbles: true }));
    t.el.blur();
    return t.el.value === next ? { ok: true, msg: '已填入意見欄' } : { ok: false, msg: '意見欄沒有接受文字，請改用複製貼上' };
  }
  async function fillDoc(text) {
    const t = find('doc');
    if (!t) return { ok: false, msg: '還沒看到文稿編輯區' };
    const want = squash(text);
    const count = () => squash(t.d.body.textContent).split(want).length - 1;
    const before = count();
    t.el.focus();
    const dt = new t.w.DataTransfer();
    dt.setData('text/plain', text);
    const taken = !t.el.dispatchEvent(new t.w.ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true }));
    await wait(400);
    if (count() > before) return { ok: true, msg: '已填入文稿' };
    if (!taken) { // 編輯器沒有處理貼上事件，才改用輸入文字，避免重複填入
      t.el.focus();
      t.d.execCommand('insertText', false, text);
      await wait(400);
      if (count() > before) return { ok: true, msg: '已填入文稿' };
    }
    return { ok: false, unsure: true, msg: '無法確認有沒有填進文稿，請看畫面；沒有出現的話，在文稿裡點一下再按 Ctrl+V' };
  }
  // 文稿裡看得到的字（每個字可能各包一層 span，所以逐字記位置）
  function chars(d) {
    const out = [];
    const tw = d.createTreeWalker(d.body, 4 /* SHOW_TEXT */);
    for (let n = tw.nextNode(); n; n = tw.nextNode()) {
      const p = n.parentElement;
      if (!p || /^(SCRIPT|STYLE|TEXTAREA)$/.test(p.tagName) || !p.getClientRects().length) continue;
      for (let i = 0; i < n.data.length; i += 1) if (squash(n.data[i])) out.push({ n, i, c: n.data[i] });
    }
    return out;
  }
  const rectOf = (d, ch) => { const r = d.createRange(); r.setStart(ch.n, ch.i); r.setEnd(ch.n, ch.i + 1); return r.getBoundingClientRect(); };
  // 對畫面上的某一點送出一次滑鼠點擊；點不到就回 false
  function clickAt(w, d, x, y) {
    const el = d.elementFromPoint(x, y);
    if (!el) return false;
    for (const [type, buttons] of [['pointerdown', 1], ['mousedown', 1], ['pointerup', 0], ['mouseup', 0], ['click', 0]]) {
      const E = type.startsWith('pointer') ? w.PointerEvent : w.MouseEvent;
      el.dispatchEvent(new E(type, { bubbles: true, cancelable: true, composed: true, view: w, clientX: x, clientY: y, screenX: x, screenY: y, button: 0, buttons, detail: 1, isPrimary: true, pointerType: 'mouse' }));
    }
    return true;
  }

  // 文稿裡「擬辦：」（沒有這一段時用「說明：」）的冒號，以及同一行冒號後面有沒有字
  function findDraft() {
    const t = find('doc');
    if (!t) return null;
    const all = chars(t.d);
    const s = all.map((x) => x.c).join('');
    let label = '擬辦：';
    let at = s.search(/擬辦[：:]/);
    if (at < 0) { label = '說明：'; at = s.search(/說明[：:]/); }
    if (at < 0) return null;
    const colon = all[at + 2];
    const b = rectOf(t.d, colon);
    const next = all[at + 3];
    const nb = next && rectOf(t.d, next);
    const mid = nb && (nb.top + nb.bottom) / 2;
    return { ...t, label, colon, used: !!(nb && mid > b.top && mid < b.bottom && nb.left >= b.right - 2), after: all.slice(at + 3).map((x) => x.c).join('') };
  }
  async function fillDraft(text) {
    const none = { ok: false, msg: '文稿裡找不到「擬辦：」或「說明：」' };
    let s = findDraft();
    if (!s) return none;
    const { label } = s;
    const want = squash(text);
    if (s.after.startsWith(want)) return { ok: true, msg: `「${label}」後面已經有這段文字，沒有重複填入` };
    if (s.used) return { ok: false, msg: `「${label}」後面已有文字，沒有填入；要加字請點好位置，再按「填入文稿游標處」` };
    s.colon.n.parentElement.scrollIntoView({ block: 'nearest', inline: 'nearest' });
    await wait(150);
    s = findDraft();
    if (!s) return none;
    const b = rectOf(s.d, s.colon);
    if (!clickAt(s.w, s.d, b.right - 1, (b.top + b.bottom) / 2)) return { ok: false, msg: `「${label}」不在畫面內，請捲到看得見的位置再按一次` };
    await wait(200);
    const res = await fillDoc(text);
    const now = findDraft();
    if (now && now.label === label && now.after.startsWith(want)) return { ok: true, msg: `已填在「${label}」後面` };
    if (res.ok) return { ok: false, msg: `文字填進文稿了，但不在「${label}」後面，請按 Ctrl+Z 復原，改用「填入文稿游標處」` };
    return res;
  }

  // 「檔號及保存年限」視窗：用輸入框前面的文字辨認欄位，分類號與案次號要在同一個視窗裡才算
  function findFile() {
    for (const { w, d, shown } of frames()) {
      if (!shown || !d.body) continue;
      const got = {};
      let buf = '';
      const tw = d.createTreeWalker(d.body, 5 /* ELEMENT | TEXT */);
      for (let n = tw.nextNode(); n; n = tw.nextNode()) {
        if (n.nodeType === 3) {
          if (!/^(SCRIPT|STYLE|TEXTAREA|OPTION)$/.test(n.parentElement.tagName)) buf = (buf + squash(n.data)).slice(-12);
        } else if (n.tagName === 'INPUT' && /^(text|number|tel|search)$/.test(n.type) && n.getClientRects().length) {
          const m = buf.match(/(分類號|案次號|保存年限)[：:]?$/);
          if (m && !n.disabled && !n.readOnly) got[m[1]] = n;
          buf = '';
        }
      }
      if (got['分類號'] && got['案次號']) return { w, d, cls: got['分類號'], caseNo: got['案次號'], keep: got['保存年限'] || null };
    }
    return null;
  }
  // 文稿上方「檔號及保存年限：」連結；has 表示後面已經有檔號
  function findFileLink() {
    for (const { w, d, shown } of frames()) {
      if (!shown || !d.body) continue;
      const all = chars(d);
      const at = all.map((x) => x.c).join('').search(/檔號及保存年限[：:]/);
      if (at < 0) continue;
      return { w, d, ch: all[at + 1], has: /\d/.test(all.slice(at + 8, at + 14).map((x) => x.c).join('')) };
    }
    return null;
  }
  function setValue(w, el, v) {
    el.focus();
    el.value = v;
    for (const n of ['input', 'keyup', 'change']) el.dispatchEvent(new w.Event(n, { bubbles: true }));
    el.blur();
  }
  async function fillFile(cls, caseNo) {
    if (!cls) return { ok: false, msg: '「我的設定」裡沒有分類號' };
    let f = findFile();
    if (!f) {
      const link = findFileLink();
      if (link && link.has) return { ok: true, msg: '文稿已有檔號，沒有更動' };
      if (link) {
        link.ch.n.parentElement.scrollIntoView({ block: 'nearest', inline: 'nearest' });
        await wait(100);
        const b = rectOf(link.d, link.ch);
        clickAt(link.w, link.d, (b.left + b.right) / 2, (b.top + b.bottom) / 2);
        for (let i = 0; i < 15 && !f; i += 1) { await wait(200); f = findFile(); }
      }
    }
    if (!f) return { ok: false, needOpen: true, msg: '檔號視窗沒有打開，請自己點「檔號及保存年限」，打開後會自動填入' };
    const jobs = [['cls', '分類號', cls], ['caseNo', '案次號', caseNo]].filter((x) => x[2]);
    const clash = jobs.find(([k, , v]) => f[k].value.trim() && f[k].value.trim() !== v);
    if (clash) return { ok: false, msg: `${clash[1]}已經有別的內容，沒有更動` };
    for (const [k, , v] of jobs) if (f[k].value.trim() !== v) setValue(f.w, f[k], v);
    await wait(300);
    const bad = jobs.find(([k, , v]) => f[k].value.trim() !== v);
    if (bad) return { ok: false, msg: `${bad[1]}沒有填成功，請自己輸入` };
    return { ok: true, msg: `已填${jobs.map(([, n, v]) => `${n} ${v}`).join('、')}，請確認保存年限後按「確定」` };
  }

  // 這份文件裡，文字符合、而且在最上層點得到的按鈕；不是剛好一個就回 null
  function button(w, d, re) {
    const hit = [];
    for (const el of d.querySelectorAll('button,input[type=button],input[type=submit],a,span,div,td')) {
      const isInput = el.tagName === 'INPUT';
      if (!isInput && el.children.length > 1) continue;
      if (!re.test(squash(isInput ? el.value : el.textContent)) || el.disabled) continue;
      const b = el.getBoundingClientRect();
      if (!b.width || !b.height) continue;
      const x = (b.left + b.right) / 2;
      const y = (b.top + b.bottom) / 2;
      const top = d.elementFromPoint(x, y);
      if (!top || !(el.contains(top) || top.contains(el)) || (top !== el && !el.contains(top) && squash(top.textContent) !== squash(el.textContent))) continue;
      if (hit.some((h) => h.el.contains(el) || el.contains(h.el))) continue;
      hit.push({ el, w, d, x, y });
    }
    return hit.length === 1 ? hit[0] : null;
  }
  // 視窗內容和「確定」可能在不同層框架：先找同一層，再往外找
  function okButton(w) {
    for (let x = w; ; x = x.parent) {
      const b = button(x, x.document, /^確定$/);
      if (b || x === window) return b;
    }
  }
  const press = (b) => !!b && clickAt(b.w, b.d, b.x, b.y);
  const until = async (fn, ms) => { for (let t = 0; ; t += 250) { const r = fn(); if (r || t >= ms) return r; await wait(250); } };
  const inFrames = (fn) => { for (const f of frames()) { if (f.shown && f.d.body) { const r = fn(f); if (r) return r; } } return null; };
  const findSend = () => inFrames(({ w, d }) => (/\/Main2\.aspx$/i.test(w.location.pathname) ? button(w, d, /^(傳送|傳送下一關)$/) : null));
  const findInfo = () => inFrames(({ w, d }) => { const s = chars(d).map((x) => x.c).join(''); return /郵寄類別/.test(s) && /摘要/.test(s) ? { w } : null; });
  // 「傳送下一關」視窗：用下拉選單前面的文字辨認「傳送方式」「收件者」
  const textOf = (sel) => (sel && sel.selectedOptions[0] ? sel.selectedOptions[0].textContent.trim() : '');
  const findNext = () => inFrames(({ w, d }) => {
    const btn = button(w, d, /^確定傳送並離開$/);
    if (!btn) return null;
    const got = {};
    let buf = '';
    const tw = d.createTreeWalker(d.body, 5 /* ELEMENT | TEXT */);
    for (let n = tw.nextNode(); n; n = tw.nextNode()) {
      if (n.nodeType === 3) {
        if (!/^(SCRIPT|STYLE|TEXTAREA|OPTION)$/.test(n.parentElement.tagName)) buf = (buf + squash(n.data)).slice(-12);
      } else if (n.tagName === 'SELECT' && n.getClientRects().length) {
        const m = buf.match(/(傳送方式|收件者)[：:]?$/);
        if (m) got[m[1]] = n;
        buf = '';
      }
    }
    return { btn, waySel: got['傳送方式'], toSel: got['收件者'], way: textOf(got['傳送方式']), to: textOf(got['收件者']) };
  });
  function choose(w, sel, opt) {
    sel.selectedIndex = opt.index;
    for (const n of ['input', 'change']) sel.dispatchEvent(new w.Event(n, { bubbles: true }));
  }
  const people = (sel) => (sel ? [...sel.options].filter((o) => o.textContent.trim() && !o.disabled && !/請選擇/.test(o.textContent)) : []);
  // known：{ name, fixed }。fixed 是老師在設定頁填的字，名單裡剛好一位含有這些字才算；不是 fixed 就要整個名字相同
  function pickTo(list, known) {
    const name = squash(known && known.name);
    const hit = name ? list.filter((o) => { const t = squash(o.textContent); return known.fixed ? t.includes(name) : t === name; }) : [];
    return hit.length === 1 ? hit[0] : null;
  }
  // 視窗剛開時兩個選單可能是空白：選「下一關流程」，等收件者名單出來再選。已經選好的不更動
  // 回傳的 trusted 表示收件者就是老師設定或確認過的那一位
  async function chooseNext(known) {
    let n = await until(() => { const x = findNext(); return x && x.way ? x : null; }, 1500) || findNext();
    if (!n) return null;
    if (!n.way && n.waySel) {
      const opt = [...n.waySel.options].find((o) => squash(o.textContent) === '下一關流程');
      if (!opt) return n;
      choose(n.btn.w, n.waySel, opt);
    }
    n = await until(() => { const x = findNext(); return x && x.way && people(x.toSel).length ? x : null; }, 6000) || findNext();
    if (!n || n.way !== '下一關流程') return n;
    await wait(300); // 名單可能分批載入
    n = findNext();
    if (!n) return null;
    if (!n.to) {
      const list = people(n.toSel);
      const opt = pickTo(list, known) || (!known.fixed && list.length === 1 ? list[0] : null);
      if (opt) { choose(n.btn.w, n.toSel, opt); await wait(300); n = findNext(); }
    }
    if (!n) return null;
    const list = people(n.toSel);
    const right = pickTo(list, known);
    return { ...n, names: list.map((o) => o.textContent.trim()), trusted: !!right && !!n.to && right.textContent.trim() === n.to };
  }
  // 老師親自按「確定傳送並離開」時記住收件者，之後同一位才自動傳送
  const learning = new WeakSet();
  function learn(next, remember) {
    if (learning.has(next.btn.d)) return;
    learning.add(next.btn.d);
    next.btn.d.addEventListener('click', (e) => {
      const n = e.isTrusted && findNext();
      if (n && n.btn.el.contains(e.target) && n.way === '下一關流程') remember(n.to);
    }, true);
  }
  // 不管有沒有被蓋住，畫面上符合文字的按鈕有幾個（用來判斷視窗還在不在、有沒有新的提示視窗）
  const countText = (re) => frames().reduce((sum, { d, shown }) => sum + (!shown || !d.body ? 0
    : [...d.querySelectorAll('button,input[type=button],input[type=submit],a,span,div,td')].filter((el) => (el.tagName === 'INPUT' || !el.children.length)
      && re.test(squash(el.tagName === 'INPUT' ? el.value : el.textContent)) && el.getClientRects().length).length), 0);
  const SEND_BTN = /^確定傳送並離開$/;
  const PROMPT_BTN = /^(確定|確認|OK|關閉|是)$/i;
  async function send(job, to, say, alive) {
    for (let i = 3; i > 0; i -= 1) {
      say(`${i} 秒後自動傳送給 ${to}。要停止請按右上角 ✕。`);
      await wait(1000);
      if (!alive()) return { ok: false, msg: '已取消自動傳送' };
    }
    const n = findNext();
    const d = findDraft();
    if (!n || n.to !== to || n.way !== '下一關流程') return { ok: false, msg: '傳送視窗的內容有變動，沒有自動傳送，請自己核對' };
    if (!d || !d.after.startsWith(squash(job.text))) return { ok: false, msg: '擬辦內容和範本不同，沒有自動傳送，請自己核對' };
    const prompts = countText(PROMPT_BTN);
    if (!press(n.btn)) return { ok: false, msg: '按不到「確定傳送並離開」，請自己按' };
    const gone = await until(() => !countText(SEND_BTN), 8000);
    if (gone) await wait(1000); // 提示視窗可能晚一點才跳出來
    if (countText(PROMPT_BTN) > prompts) return { ok: false, msg: '已按下傳送，但公文系統跳出提示，請看提示內容確認有沒有送出，先不要重複傳送' };
    return gone && !countText(SEND_BTN) ? { ok: true, final: true, sent: true, msg: `已傳送給 ${to}` } : { ok: false, msg: '已按下傳送，但視窗還在，請看畫面上的提示，先不要重複傳送' };
  }

  // 來文剛打開時還沒有「擬辦：」，要先按上方的「簽…」按鈕（.ModeBtn）。各校按的不一定是同一顆，
  // 所以不猜：記住老師親自按了哪一顆之後擬辦區才出現，下次再代按同一顆
  const modeText = (el) => squash(el.tagName === 'INPUT' ? el.value : el.textContent);
  const modeButtons = () => frames().flatMap(({ w, d, shown }) => (!shown || !d.body || !/\/Main2\.aspx$/i.test(w.location.pathname) ? []
    : [...d.querySelectorAll('.ModeBtn')].filter((el) => !el.disabled && el.getClientRects().length && modeText(el)).map(modeText)));
  const watching = new WeakSet();
  function watchMode(remember) {
    for (const { w, d } of frames()) {
      if (!/\/Main2\.aspx$/i.test(w.location.pathname) || watching.has(d)) continue;
      watching.add(d);
      d.addEventListener('click', async (e) => {
        const el = e.isTrusted && e.target.closest && e.target.closest('.ModeBtn');
        if (!el || findDraft()) return;
        const name = modeText(el);
        if (name && await until(findDraft, 20000)) remember(name);
      }, true);
    }
  }
  function pressMode(names) {
    for (const name of names) {
      const re = new RegExp(`^${name.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}$`);
      const b = inFrames(({ w, d }) => (/\/Main2\.aspx$/i.test(w.location.pathname) ? button(w, d, re) : null));
      if (b && b.el.classList.contains('ModeBtn') && press(b)) return name;
    }
    return '';
  }

  /* 填擬辦 → 填檔號 → 傳送 → 文件資訊，停在「傳送下一關」。
   * memory.get／set：記住每個分類號第一次由老師選的保存年限；memory.next：下一關收件者；alive：對照卡被關掉就停。 */
  async function prepare(job, say, memory, alive) {
    const stop = (msg) => ({ ok: false, msg });
    if (job.coUnit || (job.coUnits || []).length) return stop('這個範本有會辦對象，請自己設定會辦後再傳送');
    if (/\{[^}]+\}/.test(job.text)) return stop('擬辦內容還有 { } 要改成實際內容，請改好後再傳送');
    if (!findNext()) {
      say('等公文系統載入完成…');
      await until(() => !alive() || findSend(), 15000); // 「傳送下一關」比擬辦區晚幾秒出現
      if (!alive()) return stop('已停止');
      say('1／3 填擬辦文字…');
      const a = await fillDraft(job.text);
      if (!a.ok) return a;
      say('2／3 填檔號…');
      let r = await fillFile(job.fileClass, job.caseNo);
      if (!r.ok && r.needOpen) {
        say(`⚠ ${r.msg}。`);
        await until(() => !alive() || findFile(), 120000);
        if (!alive()) return stop('已停止');
        r = await fillFile(job.fileClass, job.caseNo);
      }
      if (!r.ok) return r;
      let f = findFile();
      if (f) {
        const known = await memory.get(job.fileClass);
        if (known && f.keep && !f.keep.value.trim()) { setValue(f.w, f.keep, known); await wait(200); }
        let last = f.keep ? f.keep.value.trim() : '';
        const auto = (known !== undefined || last) && press(okButton(f.w));
        if (!auto) say('2／3 請在檔號視窗選好保存年限，再按「確定」，會自動接著往下。');
        await until(() => { f = findFile(); if (f && f.keep) last = f.keep.value.trim(); return !alive() || !f; }, auto ? 6000 : 300000);
        if (!alive()) return stop('已停止');
        if (f) return stop('檔號視窗沒有關閉，請看視窗上的提示，處理好後再按一次');
        const set = await until(() => { const l = findFileLink(); return !l || l.has; }, 3000);
        if (!set) return stop('看不到檔號設定完成，請檢查「檔號及保存年限」後再按一次');
        await memory.set(job.fileClass, last);
      }
      say('3／3 開啟傳送視窗…');
      if (!press(findSend())) return stop('找不到「傳送」按鈕，請自己按傳送');
      let infoDone = false;
      await until(() => {
        if (!alive() || findNext()) return true;
        const info = !infoDone && findInfo();
        if (info) infoDone = press(okButton(info.w));
        return false;
      }, 20000);
      if (!alive()) return stop('已停止');
    }
    say('3／3 選擇下一關與收件者…');
    const known = await memory.next();
    const next = await chooseNext(known);
    if (!next) return stop('「傳送下一關」視窗沒有出現，請看畫面上的提示');
    if (!next.to) return { ok: false, next, msg: known.fixed && next.names
      ? `收件者名單裡，含有「${known.name}」的不是剛好一位，請自己選。名單上是：${next.names.join('、')}。可到「我的設定」把「下一關收件者」改成名單上的寫法`
      : '請在「傳送下一關」視窗選好收件者，再按「確定傳送並離開」' };
    return { ok: true, final: true, next, msg: `已準備好傳送。${next.way ? `傳送方式：${next.way}；` : ''}收件者：${next.to}。核對無誤後，請自己按「確定傳送並離開」` };
  }
  globalThis.GW_TN_FILL = { prepare, learn, send, modeButtons, watchMode, pressMode, find, findDraft, findFile, findFileLink, hasDocNo, fillMemo, fillDoc, fillDraft, fillFile };
})();
