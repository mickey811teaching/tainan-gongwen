/*
 * 「抓欄位結構」按鈕（台南版對接用）：公文製作頁不能開 F12，改由老師按一下產生欄位清單，自己看過再複製給開發者。
 * 只讀取、不修改、不連網。欄位內容一律不讀；畫面文字只留下 KEYS 裡的固定用語，其他文字（姓名、主旨…）不會輸出。
 * 對接完成後把 edition.js 的 fieldProbe 改成 false 即可隱藏。
 */
(function () {
  'use strict';
  if (window.top !== window || window.__gwProbe || !(globalThis.GW_EDITION || {}).fieldProbe) return;
  window.__gwProbe = true;

  const KEYS = /簽辦|便簽|擬辦|意見|說明|主旨|文號|分類號|案次號|檔號|決行|層級|會辦|單位|保存年限|儲存|存檔|暫存|傳送|送出|歸檔|簽核|簽收|列印|附件|新增|編輯|修改|刪除|確定|取消|關閉|開啟|插入|範本|詞庫|片語|簽|擬/g;
  const words = (s) => [...new Set(String(s || '').slice(0, 200).match(KEYS) || [])].slice(0, 4).join('/');
  // id／name／class 只保留英數與符號，3 位以上數字遮成 #（可能是文號）
  const safe = (s) => String(s || '').replace(/[^\x21-\x7e ]+/g, '?').replace(/\d{3,}/g, '#').replace(/\s+/g, ' ').trim().slice(0, 80);
  const pathOf = (u) => { try { const x = new URL(u, location.href); return /^https?:$/.test(x.protocol) ? safe(x.origin + x.pathname) : x.protocol; } catch (e) { return ''; } };
  const isBtn = (e) => /^(BUTTON|A)$/.test(e.tagName) || e.getAttribute('role') === 'button' || /^(button|submit|image)$/.test(e.type || '') || e.hasAttribute('onclick') || e.hasAttribute('data-speed-action') || e.hasAttribute('data-speed-control');
  const SEL = 'textarea,input:not([type=hidden]),select,[contenteditable],iframe,frame,object,embed,canvas,button,[role=button],[role=textbox],[role=tab],[onclick],[data-speed-action],[data-speed-control],[data-role]';

  function labelOf(e) {
    const lab = e.labels && e.labels[0];
    const cell = e.closest('td');
    const prev = cell && cell.previousElementSibling;
    return words([e.title, e.getAttribute('placeholder'), e.getAttribute('aria-label'), lab && lab.textContent, prev && prev.textContent].filter(Boolean).join(' '));
  }
  function line(e) {
    const attr = (n) => (e.getAttribute(n) ? `${n}=${safe(e.getAttribute(n))}` : '');
    const box = e.getBoundingClientRect();
    const text = isBtn(e) ? words(e.tagName === 'INPUT' ? e.value : e.textContent) : '';
    const label = labelOf(e);
    return [e.tagName.toLowerCase(), attr('type'), attr('id'), attr('name'), attr('class'), attr('role'), attr('data-role'), attr('data-speed-id'), attr('data-speed-action'), attr('data-speed-control'),
      e.src && /^(IFRAME|FRAME|EMBED)$/.test(e.tagName) ? `src=${pathOf(e.src)}` : '',
      e.isContentEditable ? '可編輯' : '', e.readOnly ? '唯讀' : '', e.disabled ? '停用' : '',
      box.width && box.height ? `${Math.round(box.width)}x${Math.round(box.height)}` : '隱藏',
      text && `按鈕=${text}`, label && `標示=${label}`].filter(Boolean).join(' ');
  }
  function walkRoot(root, out) {
    let n = 0;
    for (const e of root.querySelectorAll(SEL)) {
      if (e.closest('[id^="gw-"],[class^="gw-"],[class*=" gw-"]')) continue; // 擴充功能自己的畫面
      if ((n += 1) > 400) { out.push('（超過 400 個，其餘略）'); break; }
      out.push(line(e));
    }
    for (const e of root.querySelectorAll('*')) {
      if (e.shadowRoot && !/^gw-/.test(e.id)) { out.push(`-- shadow ${safe(e.tagName)} id=${safe(e.id)}`); walkRoot(e.shadowRoot, out); }
    }
  }
  // 文稿編輯器的「檔號、擬辦」不是表單欄位：列出這些固定用語所在的元素層級（不輸出其他文字）
  function labels(d, out) {
    const cs = [];
    const tw = d.createTreeWalker(d.body || d.documentElement, 4);
    for (let n = tw.nextNode(); n && cs.length < 60000; n = tw.nextNode()) {
      const p = n.parentElement;
      if (!p || /^(SCRIPT|STYLE|TEXTAREA|OPTION)$/.test(p.tagName) || p.closest('[id^="gw-"],[class^="gw-"]')) continue;
      for (const c of n.data.split('')) if (/\S/.test(c)) cs.push([c, p]);
    }
    const all = [...cs.map((x) => x[0]).join('').matchAll(/檔號|分類號|案次號|保存年限|主旨|說明|擬辦|決行|層級|會辦/g)].slice(0, 40);
    for (const m of all) {
      const chain = [];
      const at = m.index;
      for (let e = cs[at] && cs[at][1]; e && e !== d.documentElement && chain.length < 5; e = e.parentElement) {
        chain.push([e.tagName.toLowerCase(), e.id && `#${safe(e.id)}`, e.getAttribute('class') && `.${safe(e.getAttribute('class'))}`, e.getAttribute('name') && `[${safe(e.getAttribute('name'))}]`, e.isContentEditable && '可編輯'].filter(Boolean).join(''));
      }
      const b = cs[at] && cs[at][1].getBoundingClientRect();
      out.push(`文字「${m[0]}」${b && b.width ? '' : '隱藏 '} ${chain.join(' < ')}`);
    }
  }
  function walkWin(w, name, out) {
    let d;
    try { d = w.document; if (!d.documentElement) throw new Error(); } catch (e) { out.push(`== ${name}（不同網站的框架，讀不到）`); return; }
    const libs = [...new Set([...d.scripts].map((s) => s.src && pathOf(s.src).split('/').pop()).filter(Boolean))].slice(0, 40);
    out.push(`== ${name} ${pathOf(w.location.href)}${d.designMode === 'on' ? ' designMode' : ''}`, `程式檔：${libs.join(', ') || '無'}`);
    walkRoot(d, out);
    labels(d, out);
    for (let i = 0; i < w.frames.length; i += 1) walkWin(w.frames[i], `${name}>${i}`, out);
  }
  function collect() {
    const out = [`台南公文欄位結構 v${chrome.runtime.getManifest().version}`];
    walkWin(window, '頁', out);
    return out.join('\n');
  }

  const host = document.createElement('div');
  host.id = 'gw-probe-host';
  const sh = host.attachShadow({ mode: 'open' });
  sh.innerHTML = `<style>
      :host { all: initial; }
      .w { position: fixed; right: 16px; bottom: 16px; z-index: 2147483001; font: 14px/1.6 "Microsoft JhengHei", "PingFang TC", "Noto Sans TC", sans-serif; color: #1c2a21; }
      button { font: inherit; cursor: pointer; border-radius: 8px; border: 1px solid #167942; background: #fff; color: #126637; padding: 7px 12px; }
      button.main { background: #167942; color: #fff; font-weight: 700; }
      .p { width: min(460px, calc(100vw - 32px)); box-sizing: border-box; background: #fff; border: 1px solid #b9cdbf; border-radius: 12px; box-shadow: 0 8px 28px rgba(0,0,0,.25); padding: 14px; }
      .p[hidden], .open[hidden] { display: none; }
      p { margin: 0 0 8px; }
      textarea { width: 100%; height: 200px; box-sizing: border-box; font: 12px/1.5 Consolas, monospace; }
      .r { display: flex; gap: 8px; margin-top: 8px; }
    </style>
    <div class="w"><button class="open" type="button">🔍 抓欄位結構</button>
      <div class="p" hidden><p><b>欄位結構</b>：不含欄位內容。請先看過一遍，再複製貼給 Claude。</p>
        <textarea readonly aria-label="欄位結構"></textarea>
        <div class="r"><button class="main copy" type="button">複製</button><button class="again" type="button">重新抓取</button><button class="x" type="button">關閉</button></div></div></div>`;
  document.documentElement.append(host);
  const $ = (s) => sh.querySelector(s);
  const show = (on) => { $('.p').hidden = !on; $('.open').hidden = on; };
  const run = () => { $('textarea').value = collect(); show(true); };
  $('.open').addEventListener('click', run);
  $('.again').addEventListener('click', run);
  $('.x').addEventListener('click', () => show(false));
  $('.copy').addEventListener('click', async () => {
    const t = $('textarea');
    let ok = false;
    try { await navigator.clipboard.writeText(t.value); ok = true; } catch (e) { t.focus(); t.select(); try { ok = document.execCommand('copy'); } catch (e2) { /* ignore */ } }
    $('.copy').textContent = ok ? '✓ 已複製' : '請按 Ctrl+C';
    setTimeout(() => { $('.copy').textContent = '複製'; }, 2500);
  });
})();
