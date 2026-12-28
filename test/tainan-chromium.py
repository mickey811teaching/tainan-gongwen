"""台南版實機驗證（真實 Chromium 載入擴充功能；公文系統與校網頁面為模擬內容，不會連到正式主機）
用法：python test/tainan-chromium.py [截圖資料夾]
"""
import os
import sys
import re
import tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright

if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')

EXT = Path(__file__).resolve().parent.parent / 'extension'
SHOTS = Path(sys.argv[1]) if len(sys.argv) > 1 else None
PART = os.environ.get('GW_PART', '')  # fill：只測公文製作頁填入與傳送；rest：其他；不設定就全測（兩半可同時跑）
LIST = 'https://odm.tn.edu.tw/SPEED30/list'
EDITOR = 'https://odm.tn.edu.tw/SPEED30/SUPERDESK/SUPERDESK/EIC/doc'
results = []


def check(name, ok, extra=''):
    results.append(f"{'通過' if ok else '失敗'}：{name}{('（' + str(extra)[:300] + '）') if extra and not ok else ''}")


def row(no, subject, decision):
    return (f'<tr><td><input type="checkbox"></td><td><a href="#" data-speed-id="docNumber" data-speed-action="HandleDocument">{no}</a></td>'
            f'<td>{subject}</td><td>臺南市政府教育局</td><td>116/01/05</td><td>{decision}</td></tr>')


LIST_HTML = f"""<!doctype html><meta charset="utf-8"><body>
<a href="#" data-speed-id="DecisionArchiveNotes" id="arch">決行歸檔註記</a>
<div class="k-grid"><div class="k-grid-header"><table><colgroup><col><col><col><col><col><col></colgroup><thead><tr>
<th></th><th data-field="DocNumber">公文文號</th><th data-field="SubjectDisplay">主旨</th><th data-field="SourceDepartment">來文機關</th><th data-field="Deadline">限辦日期</th><th data-field="DecisionDate">決行</th>
</tr></thead></table></div><div class="k-grid-content"><table><colgroup><col><col><col><col><col><col></colgroup><tbody>
{row('1150000001', '檢送教師研習實施計畫，請查照。', '')}{row('1150000002', '測試存查公文', '決')}{row('1150000003', '視窗關不掉', '決')}{row('1150000004', '留在清單', '決')}{row('1150000005', '正常', '決')}</tbody></table></div></div>
<script>
  window.opened = [];
  document.querySelectorAll('[data-speed-action]').forEach((a) => a.addEventListener('click', (e) => {{ e.preventDefault(); window.opened.push(a.textContent.trim()); }}));
  window.saved = 0;
  window.jQuery = (el) => ({{ data: () => ({{ value(v) {{ el.value = v; }}, trigger() {{ document.querySelector('#RetentionPeriod').value = '5'; }} }}), trigger() {{}} }});
  document.querySelector('#arch').addEventListener('click', (e) => {{
    e.preventDefault();
    const no = document.querySelector('tbody input:checked').closest('tr').querySelector('a').textContent;
    const d = document.createElement('div'); d.className = 'form-box';
    d.innerHTML = '<form id="NoteDecisionAndSendArchiveInfo"><input id="DocNumber" value="' + no + '"><input id="DecisionType"><input id="RetentionPeriod"></form><a data-speed-control="Save">送出</a>';
    d.querySelector('a').addEventListener('click', () => {{ window.saved += 1; window.savedType = d.querySelector('#DecisionType').value; if (no !== '1150000003') d.remove(); if (!/0000(3|4)$/.test(no)) setTimeout(() => {{ [...document.querySelectorAll('tbody tr')].find((r) => r.textContent.includes(no)).remove(); }}, 300); }});
    document.body.append(d);
  }});
</script>"""
EDITOR_HTML = '<!doctype html><meta charset="utf-8"><body><p>模擬的台南公文製作頁</p><p>傳送歸檔</p><textarea id="t"></textarea>'
HOME_HTML = """<!doctype html><meta charset="utf-8"><body>
<a href="/modules/school/index.php?department_id=2&amp;zone_id=0&amp;page_id=13&amp;content_id=5&amp;type=news">公告一</a>
<a href="/modules/school/index.php?department_id=3&amp;zone_id=0&amp;page_id=23&amp;type=news">學務處</a>"""

# 依台南實際校網的結構：選單沒有處室名稱，處室頁的標題才有；「業務職掌」也帶 type=news
CREATE_HTML = '<!doctype html><meta charset="utf-8"><title>測試國小</title><body><form id="myForm" name="myForm" action="index.php"><input id="content_title" name="content_title"><select name="uid"><option value="1">甲</select><textarea name="content"></textarea></form>'


def menu_site(route):
    d = (re.search(r'department_id=(\d+)', route.request.url) or [0, ''])[1]
    name = {'2': '教務處', '3': '總務處', '4': '學務處'}.get(d, '')
    links = ''.join(f'<a href="/modules/school/index.php?department_id={i}&amp;page_id={i}2&amp;type=news">完整業務職掌</a>'
                    f'<a href="/modules/school/index.php?department_id={i}&amp;page_id={i}3">校園公告</a>' for i in (2, 3, 4))
    route.fulfill(content_type='text/html; charset=utf-8', body=f'<!doctype html><title>測試國小 - {name or "歡迎光臨"}</title><body>{links}'
                  '<a href="/modules/school/index.php?department_id=2&amp;page_id=23&amp;content_id=9&amp;type=news">學務處</a>')


CFG = """() => chrome.storage.local.set({ odisGuideDismissed: true, gwConfig: { version: 1, office: '教務處', title: '教學組長',
  classes: [{ cls: '012', name: '教學業務', caseNo: '1' }],
  templates: [{ label: '出差研習', text: '擬：參加「{活動}」。', level: '第一層決行', coUnits: [{ unit: '王小明', parent: '人事室' }] }] } })"""

with sync_playwright() as pw, tempfile.TemporaryDirectory() as tmp:
    ctx = pw.chromium.launch_persistent_context(
        tmp, channel='chromium', headless=True, viewport={'width': 1200, 'height': 760}, device_scale_factor=2 if SHOTS else 1,
        args=[f'--disable-extensions-except={EXT}', f'--load-extension={EXT}'])
    ctx.set_default_timeout(8000)
    ctx.grant_permissions(['clipboard-read', 'clipboard-write'], origin='https://odm.tn.edu.tw')
    html = lambda body: (lambda r: r.fulfill(content_type='text/html; charset=utf-8', body=body))
    ctx.route(LIST, html(LIST_HTML))
    ctx.route(EDITOR, html(EDITOR_HTML))
    ctx.route('https://www.demo.tn.edu.tw/**', html(HOME_HTML))
    ctx.route('https://www.menu.tn.edu.tw/**', menu_site)
    sw = ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event('serviceworker', timeout=15000)
    sw.evaluate(CFG)

    # 1. 清單：按鈕、簽辦選單、複製
    p = ctx.new_page()
    errs = []
    p.on('pageerror', lambda e: errs.append(str(e)))
    p.goto(LIST)
    p.wait_for_selector('.gw-btn.sign')
    check('主辦列有「簽辦」、決行列有「歸檔」', p.locator('.gw-btn.sign').count() == 1 and p.locator('td .gw-btn.archive').count() == 4)
    check('沒有對接的送校網／存檔／轉寄不顯示', p.locator('.gw-btn.post, .gw-btn.save, .gw-btn.email').count() == 0)
    p.click('.gw-btn.sign')
    menu = p.locator('.gw-signmenu')
    check('有會辦對象的範本不標示自動傳送', '⚡' not in menu.inner_text() and p.locator('[name=gw-auto]').count() == 0, menu.inner_text())
    if SHOTS:
        p.screenshot(path=str(SHOTS / 'tn-list.png'))
    p.click('.gw-sm-tpl[data-i="0"]')
    p.wait_for_function('() => window.opened.length === 1')
    check('點範本後開啟同一份公文', p.evaluate('window.opened') == ['1150000001'])
    check('擬辦文字已在剪貼簿', p.evaluate('navigator.clipboard.readText()') == '擬：參加「{活動}」。')

    # 2. 公文製作頁：對照卡
    e = ctx.new_page()
    e.on('pageerror', lambda x: errs.append(str(x)))
    e.goto(EDITOR)
    e.wait_for_selector('.assist.show')
    card = e.locator('.assist').inner_text()
    check('對照卡列出文號、檔號、案次號、決行層級、會辦對象', all(s in card for s in ('1150000001', '012', '1', '第一層決行', '人事室 王小明')), card)
    check('有佔位字時提醒自己改', '自己改成實際內容' in card, card)
    e.locator('.as-copy').nth(1).click()
    check('可單獨複製分類號', e.evaluate('navigator.clipboard.readText()') == '012')
    check('不會誤切成桃園的一鍵歸檔模式', not e.locator('.mode-archive').is_visible())
    if SHOTS:
        e.screenshot(path=str(SHOTS / 'tn-editor.png'))
    e.click('.as-x')
    e.click('.fab-sign')
    e.click('.tpl[data-i="0"]')
    check('左下角範本面板也會打開對照卡', e.locator('.assist').is_visible())
    e.close()

    # 2b. 抓欄位結構：抓得到框架裡的編輯區，且不外洩內容
    q = ctx.new_page()
    q.on('pageerror', lambda x: errs.append(str(x)))
    ctx.route(EDITOR + '2', html("""<!doctype html><meta charset="utf-8"><table><tr><td>擬辦意見 王小明</td><td><textarea id="opinion">機密內容</textarea></td></tr></table>
      <input name="subj" value="機密主旨"><button id="b1141234567">傳送 王小明</button><a onclick="x('1141234567')">機密主旨公文</a>
      <iframe srcdoc="<body contenteditable id=ed>機密內文</body>"></iframe><iframe src="https://www.demo.tn.edu.tw/x?no=1141234567"></iframe>"""))
    q.goto(EDITOR + '2')
    q.click('#gw-probe-host .open')
    txt = q.locator('#gw-probe-host textarea').input_value()
    check('抓欄位結構：找到擬辦欄、按鈕與框架編輯區', all(s in txt for s in ('id=opinion', '標示=擬辦/意見', '按鈕=傳送', 'id=ed 可編輯', '讀不到')), txt)
    check('抓欄位結構：不含內容、姓名與文號', not any(s in txt for s in ('機密', '王小明', '1234567')), txt)
    q.click('#gw-probe-host .copy')
    q.wait_for_timeout(200)
    check('抓欄位結構：可複製', q.evaluate('navigator.clipboard.readText()').replace('\r', '') == txt)
    if SHOTS:
        q.screenshot(path=str(SHOTS / 'tn-probe.png'))
    q.close()

    if PART != 'rest':
        # 2c. 填入擬辦文字：依實際抓到的框架層級（EIC > Main2 > CurrOpn／DocForm > paraeditx > jdoc）
        B = 'https://odm.tn.edu.tw/file_system/docnet/'
        H = '<!doctype html><meta charset="utf-8"><body>'
        JDOC = H + """<div id=out>主旨：</div><textarea id=input_elem style="width:25px;height:25px"></textarea><script>
          const i=document.querySelector('#input_elem'),o=document.querySelector('#out');MODE</script>"""
        PASTE = "i.addEventListener('paste',e=>{e.preventDefault();o.append(e.clipboardData.getData('text/plain'))})"
        INPUT = "i.addEventListener('input',e=>{o.append(i.value);i.value=''})"
        jmode = {'m': PASTE}
        ctx.route(EDITOR + '3', html(H + f'<iframe src="{B}module/Main2.aspx" width=1100 height=600></iframe>'))
        ctx.route(B + 'module/Main2.aspx', html(H + """文號 1150000001 <button onclick="document.querySelectorAll('iframe').forEach(f=>f.style.display='')">簽</button>
          <iframe name=DocForm style="display:none" width=700 height=250 src="../frame/DocForm.htm"></iframe><iframe name=CurrOpn style="display:none" src="../frame/CurrOpn.htm"></iframe>"""))
        ctx.route(B + 'frame/DocForm.htm', html(H + '<iframe width=600 height=200 src="../instance/paraeditx.htm"></iframe>'))
        ctx.route(B + 'instance/paraeditx.htm', html(H + '<iframe id=paraedit width=500 height=150 src="../jdocs2/jdoc.htm"></iframe>'))
        ctx.route(B + 'jdocs2/jdoc.htm', lambda r: r.fulfill(content_type='text/html; charset=utf-8', body=JDOC.replace('MODE', jmode['m'])))
        ctx.route(B + 'frame/CurrOpn.htm', html(H + """<textarea id=txtMemo></textarea><script>window.ev=[];['input','change','blur'].forEach(n=>txtMemo.addEventListener(n,()=>ev.push(n)))</script>"""))
        JOB = "(no) => chrome.storage.local.set({ pendingSign: { docNo: no, ts: Date.now(), label: '存參', text: '擬存參\\n第二行', level: '第二層決行', fileClass: '012', caseNo: '1' } })"

        def open_job(no):
            t = ctx.new_page()
            t.on('pageerror', lambda x: errs.append(str(x)))
            sw.evaluate(JOB, no)
            t.goto(EDITOR + '3')
            t.wait_for_selector('.assist.show')
            fr = lambda n: next(f for f in t.frames if f.url.endswith(n))
            return t, fr
        T = '擬存參\n第二行'
        sw.evaluate("() => chrome.storage.local.set({ tnAutoSend: false })")
        t, fr = open_job('1150000001')
        t.wait_for_timeout(300)
        check('輸入區出現前按鈕不能按，並提示先按「簽」', t.locator('.as-memo').is_disabled() and '請先按' in t.inner_text('.as-state'))
        fr('Main2.aspx').click('button')
        t.wait_for_selector('.as-memo:enabled')
        check('沒勾選自動時不會自己填', fr('CurrOpn.htm').input_value('#txtMemo') == '')
        t.click('.as-memo')
        check('一鍵填入意見欄並觸發事件', fr('CurrOpn.htm').input_value('#txtMemo') == T and set(fr('CurrOpn.htm').evaluate('ev')) >= {'input', 'change'})
        t.click('.as-memo')
        check('再按一次不會重複', fr('CurrOpn.htm').input_value('#txtMemo') == T)
        fr('CurrOpn.htm').fill('#txtMemo', '原有意見')
        t.click('.as-memo')
        check('原有內容保留、接在後面', fr('CurrOpn.htm').input_value('#txtMemo') == '原有意見\n' + T)
        t.click('.as-doc')
        t.wait_for_timeout(1000)
        check('填入文稿（貼上事件）只填一次', fr('jdoc.htm').inner_text('#out').count('擬存參') == 1 and '已填入文稿' in t.inner_text('.as-state'), t.inner_text('.as-state'))
        if SHOTS:
            t.screenshot(path=str(SHOTS / 'tn-fill.png'))
        check('沒有「擬辦：」時主按鈕不能按', t.locator('.as-draft').is_disabled())
        t.close()
        for mode, name in ((INPUT, '輸入事件'), ('', '不支援')):
            jmode['m'] = mode
            t, fr = open_job('')
            fr('Main2.aspx').click('button')
            t.wait_for_selector('.as-doc:enabled')
            t.click('.as-doc')
            t.wait_for_timeout(1200)
            n = fr('jdoc.htm').inner_text('#out').count('擬存參')
            st = t.inner_text('.as-state')
            check(f'填入文稿（{name}）結果如實回報', (n == 1 and '已填入' in st) if mode else (n == 0 and 'Ctrl+V' in st), f'{n} {st}')
            t.close()
        # 逐字 span 的文稿：滑鼠點哪一行，游標就在哪一行（預設在主旨）
        LINES = '''o.innerHTML='';window.ln=['主旨：','說明：','擬辦：EXTRA'].map(s=>{const l=document.createElement('div');[...s].forEach(c=>{const x=document.createElement('span');x.textContent=c;l.append(x)});o.append(l);return l});window.cur=ln[0];
          CLICK;i.addEventListener('paste',e=>{e.preventDefault();cur.append(e.clipboardData.getData('text/plain'))})'''
        CLICK = "document.addEventListener('mousedown',e=>{const l=ln.find(l=>l.contains(e.target));if(l)cur=l})"
        GOOD = LINES.replace('CLICK', CLICK)

        def open_draft(js, no='1150000001'):
            jmode['m'] = js
            t, fr = open_job(no)
            fr('Main2.aspx').click('button')
            t.wait_for_timeout(1700)
            return t, fr, (lambda: fr('jdoc.htm').evaluate('ln.map(l=>l.textContent)')), (lambda: t.inner_text('.as-state'))
        t, fr, lines, st = open_draft(GOOD.replace('EXTRA', ''))
        check('沒勾選自動時不會自己填擬辦', lines() == ['主旨：', '說明：', '擬辦：'], lines())
        t.click('.as-draft')
        t.wait_for_timeout(1000)
        check('填在「擬辦：」冒號後面', lines() == ['主旨：', '說明：', '擬辦：' + T] and '已填在' in st(), f'{lines()} {st()}')
        t.click('.as-draft')
        t.wait_for_timeout(1000)
        check('擬辦再按一次不會重複', lines()[2] == '擬辦：' + T, lines())
        if SHOTS:
            t.screenshot(path=str(SHOTS / 'tn-draft.png'))
        t.click('#gw-probe-host .open')
        pt = t.locator('#gw-probe-host textarea').input_value()
        check('抓欄位結構：列出擬辦所在元素、不含內文', '文字「擬辦」 span < div < div#out' in pt and '擬存參' not in pt, pt)
        t.check('.as-auto')
        t.close()
        t, fr, lines, st = open_draft(GOOD.replace('EXTRA', ''))
        check('勾選後自動填在「擬辦：」後面', lines() == ['主旨：', '說明：', '擬辦：' + T], f'{lines()} {st()}')
        t.click('.as-x')
        t.close()
        t, fr, lines, st = open_draft(GOOD.replace('EXTRA', '原有文字'))
        check('「擬辦：」已有文字時不填', lines()[2] == '擬辦：原有文字' and '已有文字' in st(), f'{lines()} {st()}')
        t.close()
        t, fr, lines, st = open_draft(LINES.replace('CLICK', '').replace('EXTRA', ''))
        check('填錯位置時如實回報', 'Ctrl+Z' in st(), f'{lines()} {st()}')
        t.close()
        # 檔號視窗：DocForm 的連結打開 Main2 裡的視窗
        def doc_form(link):
            ctx.unroute(B + 'frame/DocForm.htm')
            ctx.route(B + 'frame/DocForm.htm', html(H + f'<div>{link}　管理整合資訊：1150000001</div><iframe width=600 height=200 src="../instance/paraeditx.htm"></iframe>'))
        DLG = '''<div>檔號及保存年限</div><table><tr><td>檔號</td><td>年　度<input id=y value=115><br>分類號<input id=c><br>案次號<input id=k><br>卷次號<input id=v></td></tr><tr><td>保存年限</td><td><input id=r></td></tr></table><button onclick="window.oked=1">確定</button>'''
        ONCLICK = "parent.document.body.insertAdjacentHTML('afterbegin', window.D)"
        LINK = f'<a href="#" onclick="{ONCLICK};return false">檔號及保存年限：</a><script>window.D={DLG!r}</script>'
        vals = lambda fr: fr('Main2.aspx').evaluate("['y','c','k','v','r'].map(i=>(document.getElementById(i)||{}).value)")
        doc_form(LINK)
        t, fr, lines, st = open_draft(GOOD.replace('EXTRA', ''))
        t.wait_for_timeout(1200)
        check('自動填擬辦後，打開檔號視窗填分類號與案次號', lines()[2] == '擬辦：' + T and vals(fr) == ['115', '012', '1', '', ''] and '分類號 012' in st(), f'{lines()} {vals(fr)} {st()}')
        check('檔號視窗不會自動按確定', fr('Main2.aspx').evaluate('window.oked') is None)
        if SHOTS:
            t.screenshot(path=str(SHOTS / 'tn-file.png'))
        fr('Main2.aspx').fill('#c', '999')
        t.click('.as-file')
        t.wait_for_timeout(700)
        check('分類號已有別的內容時不更動', vals(fr)[1] == '999' and '沒有更動' in st(), f'{vals(fr)} {st()}')
        t.close()
        doc_form('檔號及保存年限：')
        t, fr, lines, st = open_draft(GOOD.replace('EXTRA', ''))
        t.wait_for_timeout(3200)
        check('視窗打不開時請老師自己點', '請自己點' in st(), st())
        fr('Main2.aspx').evaluate('(h) => document.body.insertAdjacentHTML("afterbegin", h)', DLG)
        t.wait_for_timeout(1500)
        check('老師自己打開視窗後會自動填', vals(fr)[1:3] == ['012', '1'], f'{vals(fr)} {st()}')
        t.close()
        doc_form('檔號及保存年限：115/012/1')
        t, fr, lines, st = open_draft(GOOD.replace('EXTRA', '').replace("'擬辦：'", "'備註'"))
        t.wait_for_timeout(500)
        check('文稿已有檔號時不更動；沒有「擬辦：」就填在「說明：」後面', lines()[1] == '說明：' + T and '已有檔號' in st(), f'{lines()} {st()}')
        t.close()
        # 填好並準備傳送：檔號 → 傳送 → 文件資訊 → 停在傳送下一關
        CLOSE = "this.closest('.dlg').remove()"
        SETNO = "frames[0].document.querySelector('a').insertAdjacentText('afterend',['y','c','k'].map(i=>document.getElementById(i).value).join('/'))"
        DLG2 = '<div class=dlg>' + DLG.replace('window.oked=1', SETNO + ';' + CLOSE) + '</div>'
        INFO = '<div class=dlg><b>文件資訊</b><table><tr><td>摘要</td><td><textarea></textarea></td></tr><tr><td>郵寄類別</td><td><select></select></td></tr></table><input type=button value=確定 onclick="' + CLOSE + ';show(NEXT)"><input type=button value=取消></div>'
        NEXT = '<div class=dlg><table><tr><td>傳送方式</td><td><select onchange="loadTo(this)"><option><option>下一關流程<option>自選流程</select></td></tr><tr><td>收 件 者</td><td><select id=to></select></td></tr></table><button onclick="window.sent=1">確定傳送並離開</button><button>取消並繼續編輯</button></div>'
        ctx.unroute(B + 'module/Main2.aspx')
        MAIN = H + f'''文號 1150000001 <button onclick="document.querySelectorAll('iframe').forEach(f=>f.style.display='')">簽</button>
          <input type=button class=MgrBtn value=傳送 onclick="show(INFO)"><iframe name=DocForm style="display:none" width=700 height=250 src="../frame/DocForm.htm"></iframe><iframe name=CurrOpn style="display:none" src="../frame/CurrOpn.htm"></iframe>
          <script>const INFO={INFO!r},NEXT={NEXT!r};function show(h){{document.body.insertAdjacentHTML('afterbegin',h)}}
          function loadTo(s){{if(s.value==='下一關流程')setTimeout(()=>{{document.getElementById('to').innerHTML=PEOPLE}},500)}}
          const PEOPLE='ONE'</script>'''
        ctx.route(B + 'module/Main2.aspx', html(MAIN.replace('ONE', '<option>[教務處]測試主任')))
        doc_form(f'<a href="#" onclick="{ONCLICK};return false">檔號及保存年限：</a><script>window.D={DLG2!r}</script>')
        t, fr, lines, st = open_draft(GOOD.replace('EXTRA', ''))
        t.wait_for_timeout(1500)
        fr('Main2.aspx').click('text=確定')
        t.click('.as-x')
        t.close()
        # 第一次：保存年限由老師選，確定後自動接著往下
        sw.evaluate("() => chrome.storage.local.set({ tnAutoFill: true, tnAutoGo: true })")
        t, fr, lines, st = open_draft(GOOD.replace('EXTRA', ''))
        t.wait_for_timeout(1200)
        check('第一次停下來等老師選保存年限', '選好保存年限' in st() and vals(fr)[1] == '012', f'{st()} {vals(fr)}')
        fr('Main2.aspx').fill('#r', '3年')
        t.wait_for_timeout(400)
        fr('Main2.aspx').click('text=/^確定$/')
        t.wait_for_function("() => /準備好傳送/.test(document.querySelector('#gw-sign-host').shadowRoot.querySelector('.as-state').textContent)")
        check('接著開到傳送下一關並顯示收件者', '下一關流程' in st() and '測試主任' in st(), st())
        check('不會自動按「確定傳送並離開」', fr('Main2.aspx').evaluate('window.sent') is None)
        if SHOTS:
            t.screenshot(path=str(SHOTS / 'tn-send.png'))
        t.close()
        t, fr, lines, st = open_draft(GOOD.replace('EXTRA', ''))
        t.wait_for_function("() => /準備好傳送/.test(document.querySelector('#gw-sign-host').shadowRoot.querySelector('.as-state').textContent)")
        check('第二次沿用保存年限、全程自動到確認前', lines()[2] == '擬辦：' + T and fr('Main2.aspx').evaluate('window.sent') is None and sw.evaluate("async () => (await chrome.storage.local.get('tnKeep')).tnKeep['012']") == '3年', st())
        t.close()
        t, fr, lines, st = open_draft(GOOD.replace('EXTRA', '原有文字'))
        t.wait_for_timeout(500)
        check('擬辦已有文字時停下，不開傳送', '已有文字' in st() and fr('Main2.aspx').locator('.dlg').count() == 0, st())
        t.close()
        # 收件者有兩位以上、系統沒先選好
        def people(h):
            ctx.unroute(B + 'module/Main2.aspx')
            ctx.route(B + 'module/Main2.aspx', html(MAIN.replace('ONE', h)))
        TWO = '<option><option>[教務處]別的主任<option>[教務處]測試主任'
        people(TWO)
        # 單純範本自動傳送：第一次由老師確認，之後同一位收件者才自動
        sw.evaluate("() => chrome.storage.local.set({ tnAutoGo: false, tnAutoFill: false, tnAutoSend: true })")
        JOB_OLD, S = JOB, lambda f: f('Main2.aspx').evaluate('window.sent')
        READY = "(re) => new RegExp(re).test(document.querySelector('#gw-sign-host').shadowRoot.querySelector('.as-state').textContent)"
        JOB = JOB_OLD.replace('擬存參\\n第二行', '網路公告周知')
        t, fr, lines, st = open_draft(GOOD.replace('EXTRA', ''))
        t.wait_for_function(READY, arg='請在「傳送下一關」視窗選好收件者')
        check('收件者不只一位時，第一次停下請老師選', S(fr) is None and fr('Main2.aspx').evaluate("document.getElementById('to').value") == '', st())
        fr('Main2.aspx').select_option('#to', '[教務處]測試主任')
        fr('Main2.aspx').click('text=確定傳送並離開')
        t.wait_for_timeout(300)
        check('記住老師親自確認的收件者', sw.evaluate("async () => (await chrome.storage.local.get('tnNext')).tnNext") == '[教務處]測試主任')
        t.close()
        t, fr, lines, st = open_draft(GOOD.replace('EXTRA', ''))
        t.wait_for_function(READY, arg='秒後自動傳送')
        t.click('.as-x')
        t.wait_for_timeout(3500)
        check('倒數時按 ✕ 就不傳送', S(fr) is None)
        t.close()
        t, fr, lines, st = open_draft(GOOD.replace('EXTRA', ''))
        fr('Main2.aspx').wait_for_function('window.sent === 1')
        check('之後自動選下一關流程與同一位收件者並傳送', lines()[2] == '擬辦：網路公告周知' and fr('Main2.aspx').evaluate("document.getElementById('to').value") == '[教務處]測試主任')
        t.close()
        sw.evaluate("() => chrome.storage.local.set({ tnNext: '' })")
        people('<option>[教務處]測試主任')
        t, fr, lines, st = open_draft(GOOD.replace('EXTRA', ''))
        t.wait_for_function(READY, arg='第一次請您親自確認')
        t.wait_for_timeout(3500)
        check('只有一位收件者時，第一次也由老師自己按', S(fr) is None, st())
        t.close()
        sw.evaluate("() => chrome.storage.local.set({ tnNext: '[教務處]測試主任' })")
        COVER = '<div style="position:fixed;inset:0;background:#fff">OOPS<button>確定</button></div>'
        for name, js in (('被提示蓋住', 'show(COVER)'), ('視窗關閉但跳出提示', "b.closest('.dlg').remove();setTimeout(()=>show(COVER),400)")):
            body = MAIN.replace('ONE', '<option>[教務處]測試主任').replace('window.sent=1', 'window.sent=1;after(this)').replace('const INFO=', f'const COVER={COVER!r};function after(b){{{js}}};const INFO=')
            ctx.unroute(B + 'module/Main2.aspx')
            ctx.route(B + 'module/Main2.aspx', html(body))
            t, fr, lines, st = open_draft(GOOD.replace('EXTRA', ''))
            fr('Main2.aspx').wait_for_function('window.sent === 1')
            t.wait_for_function(READY, arg='先不要重複傳送', timeout=15000)
            check(f'傳送後{name}：不誤報成功', '✓' not in st(), st())
            t.close()
        ok = MAIN.replace('ONE', '<option>[教務處]測試主任').replace('window.sent=1', 'window.sent=1;after(this)').replace('const INFO=', "function after(b){b.closest('.dlg').remove()};const INFO=")
        ctx.unroute(B + 'module/Main2.aspx')
        ctx.route(B + 'module/Main2.aspx', html(ok))
        t, fr, lines, st = open_draft(GOOD.replace('EXTRA', ''))
        t.wait_for_function(READY, arg='已傳送給', timeout=15000)
        check('傳送視窗真的關閉且沒有提示才回報已傳送', '✓' in st(), st())
        t.close()
        people('<option>[教務處]測試主任')
        sw.evaluate("() => chrome.storage.local.set({ tnNext: '[教務處]別人' })")
        t, fr, lines, st = open_draft(GOOD.replace('EXTRA', ''))
        t.wait_for_function(READY, arg='沒有自動傳送')
        check('收件者不同時不自動傳送', S(fr) is None, st())
        t.close()
        sw.evaluate("() => chrome.storage.local.set({ tnNext: '[教務處]測試主任', tnAutoGo: true, tnAutoFill: true })")
        JOB = JOB_OLD.replace('擬存參\\n第二行', '依說明辦理')
        t, fr, lines, st = open_draft(GOOD.replace('EXTRA', ''))
        t.wait_for_function(READY, arg='準備好傳送')
        t.wait_for_timeout(3500)
        check('其他範本一律停下等老師確認', S(fr) is None and t.locator('.as-send').count() == 0, st())
        t.close()
        # 含關鍵字就自動傳送（不必整段相同）；收件者可在設定頁指定
        JOB = JOB_OLD.replace('擬存參\\n第二行', '網路公告周知，鼓勵學生報名')
        t, fr, lines, st = open_draft(GOOD.replace('EXTRA', ''))
        fr('Main2.aspx').wait_for_function('window.sent === 1')
        check('擬辦文字含有關鍵字就自動傳送', lines()[2] == '擬辦：網路公告周知，鼓勵學生報名')
        t.close()
        people(TWO)
        sw.evaluate("() => chrome.storage.local.set({ tnNext: '[教務處]別的主任', tnSendTo: '測試主任' })")
        t, fr, lines, st = open_draft(GOOD.replace('EXTRA', ''))
        fr('Main2.aspx').wait_for_function('window.sent === 1')
        check('設定了收件者就用設定的，不用上次記住的', fr('Main2.aspx').evaluate("document.getElementById('to').value") == '[教務處]測試主任')
        t.close()
        for to in ('教務處', '教務主任'):
            sw.evaluate("(to) => chrome.storage.local.set({ tnSendTo: to })", to)
            t, fr, lines, st = open_draft(GOOD.replace('EXTRA', ''))
            t.wait_for_function(READY, arg='不是剛好一位')
            t.wait_for_timeout(3500)
            check(f'設定的收件者符合兩位或零位時不傳送（{to}）', S(fr) is None and '[教務處]別的主任' in st(), st())
            t.close()
        sw.evaluate("() => chrome.storage.local.set({ tnSendTo: '測試主任' })")
        # 從清單點範本：第一次由老師按「來文簽辦」，之後自動按，一路到傳送
        MODE = '<input type=button class=ModeBtn value=以稿代簽 onclick="window.wrong=1"><input type=button class=ModeBtn value=來文簽辦 onclick="window.mode=(window.mode||0)+1;document.querySelectorAll(\'.ModeBtn\').forEach(b=>b.style.display=\'none\');document.querySelectorAll(\'iframe\').forEach(f=>f.style.display=\'\')">'
        ctx.unroute(B + 'module/Main2.aspx')
        ctx.route(B + 'module/Main2.aspx', html(MAIN.replace('ONE', TWO).replace('<button onclick="document.querySelectorAll(\'iframe\').forEach(f=>f.style.display=\'\')">簽</button>', MODE)))
        JOB = JOB_OLD.replace('擬存參\\n第二行', '擬存參')
        jmode['m'] = GOOD.replace('EXTRA', '')
        t, fr = open_job('1150000001')
        t.wait_for_function(READY, arg='請先按公文系統上方的「以稿代簽」或「來文簽辦」')
        t.wait_for_timeout(3000)
        check('第一次不猜要按哪一顆', fr('Main2.aspx').evaluate('window.mode || window.wrong') is None)
        fr('Main2.aspx').click('[value=來文簽辦]')
        fr('Main2.aspx').wait_for_function('window.sent === 1')
        check('記住老師按的那一顆', sw.evaluate("async () => (await chrome.storage.local.get('tnMode')).tnMode")[0] == '來文簽辦')
        t.close()
        t, fr = open_job('1150000001')
        fr('Main2.aspx').wait_for_function('window.sent === 1', timeout=20000)
        check('第二次從清單點範本後全程自動', fr('Main2.aspx').evaluate('[window.mode, window.wrong || 0]') == [1, 0])
        t.close()
        t, fr = open_job('1150000009')
        t.wait_for_timeout(5000)
        t.wait_for_function(READY, arg='找不到這個文號', timeout=20000)
        check('文號不符時不填、不傳送', fr('Main2.aspx').evaluate('window.sent') is None and fr('jdoc.htm').evaluate('ln[2].textContent') == '擬辦：')
        t.close()
        # 依實際錄影：剛打開只有「創簽稿」「簡易簽辦」、沒有文號；按下後文號先出現，「傳送下一關」再晚幾秒；而且沿用舊分頁
        sw.evaluate("() => chrome.storage.local.remove('tnMode')")
        REAL = MODE.replace('以稿代簽', '創簽稿').replace('來文簽辦', '簡易簽辦').replace('window.mode=(window.mode||0)+1;', "window.mode=(window.mode||0)+1;setTimeout(()=>no.textContent='管理整合資訊：1150000001 教務處',800);setTimeout(()=>sendb.style.display='',3000);")
        body = MAIN.replace('ONE', TWO).replace('<button onclick="document.querySelectorAll(\'iframe\').forEach(f=>f.style.display=\'\')">簽</button>', REAL + '<span id=no></span>')
        body = body.replace('文號 1150000001 ', '').replace('value=傳送 onclick', 'id=sendb style="display:none" value=傳送下一關 onclick')
        ctx.unroute(B + 'module/Main2.aspx')
        ctx.route(B + 'module/Main2.aspx', html(body))
        t = ctx.new_page()
        t.on('pageerror', lambda x: errs.append(str(x)))
        t.goto(EDITOR + '3')
        t.wait_for_timeout(1200)
        sw.evaluate(JOB, '1150000001')
        t.wait_for_timeout(1800)
        check('點選前就開著的舊頁面不接手', t.locator('.assist.show').count() == 0 and sw.evaluate("async () => !!(await chrome.storage.local.get('pendingSign')).pendingSign"))
        t.reload()
        fr = lambda n: next(f for f in t.frames if f.url.endswith(n))
        t.wait_for_selector('.assist.show')
        fr('Main2.aspx').wait_for_function('window.sent === 1', timeout=30000)
        check('重新載入後接手，自動按「簡易簽辦」一路到傳送', fr('Main2.aspx').evaluate('[window.mode, window.wrong || 0]') == [1, 0] and fr('jdoc.htm').evaluate('ln[2].textContent') == '擬辦：擬存參')
        check('開始填之後就清掉工作，不會重複做', sw.evaluate("async () => !(await chrome.storage.local.get('pendingSign')).pendingSign"))
        t.close()
        sw.evaluate("() => chrome.storage.local.set({ tnSendTo: '', tnMode: [] })")
        ctx.unroute(B + 'module/Main2.aspx')
        ctx.route(B + 'module/Main2.aspx', html(MAIN.replace('ONE', '<option>[教務處]測試主任')))
        e = ctx.new_page()
        e.goto(EDITOR)
        JOB = JOB_OLD
        sw.evaluate("() => chrome.storage.local.set({ tnAutoGo: false, tnAutoSend: false, tnAutoFill: true })")
        e.close()
        doc_form('')
        # 在公文製作頁左下角直接選範本（沒有文號）
        jmode['m'] = GOOD.replace('EXTRA', '')
        t = ctx.new_page()
        t.on('pageerror', lambda x: errs.append(str(x)))
        t.goto(EDITOR + '3')
        fr = lambda n: next(f for f in t.frames if f.url.endswith(n))
        fr('Main2.aspx').click('button')
        t.click('.fab-sign')
        t.click('.tpl[data-i="0"]')
        t.wait_for_timeout(1500)
        check('在製作頁選範本也會自動帶入', fr('jdoc.htm').evaluate('ln[2].textContent') == '擬辦：擬：參加「{活動}」。', t.inner_text('.as-state'))
        t.close()
        t, fr, lines, st = open_draft(GOOD.replace('EXTRA', ''), '1150000009')
        t.wait_for_function("() => /找不到這個文號/.test(document.querySelector('#gw-sign-host').shadowRoot.querySelector('.as-state').textContent)", timeout=15000)
        check('文號不符時不自動填', lines()[2] == '擬辦：' and '找不到這個文號' in st(), f'{lines()} {st()}')
        t.close()

    if PART != 'fill':
        # 3. 歸檔
        p.locator('td .gw-btn.archive').first.click()
        p.wait_for_function('() => window.saved === 1')
        check('單筆歸檔：選「單位檔案室(存查)」並送出一次', p.evaluate('window.savedType') == '6')
        p.wait_for_function("() => !document.body.innerText.includes('1150000002')")
        p.click('.gw-btn.batch-archive')
        check('批次歸檔預設全不勾選', p.locator('#gw-batch-modal input[type=checkbox]:checked').count() == 0)
        p.wait_for_timeout(1500)
        p.click('#gw-bm-all')
        p.click('#gw-bm-go')
        p.set_default_timeout(25000)
        p.wait_for_selector('#gw-bb-resume')
        check('批次：視窗沒關就暫停，不往下一件', '視窗還開著' in p.inner_text('#gw-batch-bar') and '已完成 0/3' in p.inner_text('#gw-batch-bar') and p.evaluate('window.saved') == 2, p.inner_text('#gw-batch-bar'))
        p.click('#gw-bb-resume')
        p.wait_for_function("() => /請先送出或關閉視窗/.test(document.querySelector('#gw-batch-bar').innerText)")
        check('批次：視窗還開著時按繼續也不往下', p.evaluate('window.saved') == 2)
        p.evaluate("document.querySelector('.form-box').remove()")
        p.click('#gw-bb-resume')
        p.wait_for_function("() => /還在清單上/.test((document.querySelector('#gw-batch-bar') || {}).innerText || '')")
        check('批次：公文還在清單就暫停、不算完成', '已完成 0/' in p.inner_text('#gw-batch-bar'), p.inner_text('#gw-batch-bar'))
        p.click('#gw-bb-resume')
        p.wait_for_function("() => /確認完成 1 件/.test(document.body.innerText)")
        body = p.inner_text('body')
        check('批次：最後分開列出完成與無法確認的公文', '2 件無法確認' in body and '1150000003、1150000004' in body and p.evaluate('window.saved') == 4, body[:300])
        p.close()

        # 4. 校網網址
        full = sw.evaluate("() => ensureFullNewsCreateUrl(normalizeCreateUrl('www.demo.tn.edu.tw'), '學務處')")
        check('依處室偵測台南校網的公告頁編號', 'department_id=3&page_id=23' in full, full)
        nog = sw.evaluate("() => ensureFullNewsCreateUrl(normalizeCreateUrl('www.demo.tn.edu.tw'), '輔導室')")
        check('對不到處室時不猜 2 號處室，改開全部公告', nog.endswith('op=all_news'), nog)
        for path, want in (('op=all_news', None), ('department_id=3&page_id=23&type=news', 'department_id=3&page_id=23')):
            sw.evaluate("() => chrome.storage.local.remove('createUrl')")
            s = ctx.new_page()
            s.goto('https://www.demo.tn.edu.tw/modules/school/index.php?' + path)
            s.wait_for_timeout(600)
            got = sw.evaluate("async () => (await chrome.storage.local.get('createUrl')).createUrl || ''")
            check(f'校網按鈕只用看得出來的處室（{path[:12]}）', (got == '' and s.locator('#gongwen-autofill-fab').count() == 1) if want else (got == '' and s.locator('#gongwen-autofill-fab').count() == 0), got)
            s.close()
        M = "https://www.menu.tn.edu.tw/modules/school/index.php?op=school_content_create&department_id=%s&page_id=%s&type=news"
        for office, want in (('學務處', M % (4, 43)), ('總務處', M % (3, 33)), ('教務處', M % (2, 23))):
            got = sw.evaluate("(o) => ensureFullNewsCreateUrl(normalizeCreateUrl('www.menu.tn.edu.tw'), o)", office)
            check(f'選單沒寫處室時看處室頁標題：{office}', got == want, got)
        got = sw.evaluate("() => ensureFullNewsCreateUrl(normalizeCreateUrl('www.menu.tn.edu.tw'), '輔導室')")
        check('標題也找不到處室時開全部公告', got.endswith('op=all_news'), got)
        FORGET = '''async ([o, u]) => { await chrome.storage.local.remove('officeChecked'); await chrome.storage.local.set({ createUrl: u });
          const cfg = await chrome.storage.local.get(['createUrl', 'officeChecked']); await forgetWrongOffice(cfg, o);
          return (await chrome.storage.local.get('createUrl')).createUrl || ''; }'''
        check('以前猜錯而記住的處室會忘掉', sw.evaluate(FORGET, ['學務處', M % (2, 23)]) == '')
        check('記對的處室不會被清掉', sw.evaluate(FORGET, ['學務處', M % (4, 43)]) == M % (4, 43))
        sw.evaluate("() => chrome.storage.local.get('gwConfig').then((c) => chrome.storage.local.set({ gwConfig: { ...c.gwConfig, office: '學務處' } }))")
        for d, want in ((3, ''), (4, M % (4, 43))):
            sw.evaluate("() => chrome.storage.local.remove('createUrl')")
            s = ctx.new_page()
            s.goto(f'https://www.menu.tn.edu.tw/modules/school/index.php?department_id={d}')
            s.wait_for_selector('#gongwen-autofill-fab', state='attached')
            s.wait_for_timeout(300)
            got = sw.evaluate("async () => (await chrome.storage.local.get('createUrl')).createUrl || ''")
            check(f'逛{"自己" if want else "別的"}處室頁時{"記住" if want else "不記住"}', got == want, got)
            s.close()
        # 開過別處室的「新增公告」頁：下次送校網前要再核對，不會一直帶到別的處室
        for d, want in ((3, False), (4, True)):
            sw.evaluate("(u) => chrome.storage.local.set({ createUrl: u, officeChecked: true })", M % ((4, 43) if d == 3 else (3, 33)))
            s = ctx.new_page()
            ctx.route('https://www.menu.tn.edu.tw/**op=school_content_create**', html(CREATE_HTML))
            s.goto(M % (d, f'{d}3'))
            s.wait_for_selector('#gongwen-autofill-host', state='attached')
            s.wait_for_timeout(400)
            mem = sw.evaluate("() => chrome.storage.local.get(['createUrl', 'officeChecked'])")
            check('開啟新增公告頁後會重新核對處室', mem['createUrl'] == M % (d, f'{d}3') and mem['officeChecked'] is False, str(mem))
            s.close()
            ctx.unroute('https://www.menu.tn.edu.tw/**op=school_content_create**')
            left = sw.evaluate("async (o) => { const c = await chrome.storage.local.get(['createUrl', 'officeChecked']); await forgetWrongOffice(c, o); return (await chrome.storage.local.get('createUrl')).createUrl || ''; }", '學務處')
            check('核對後' + ('保留自己的處室' if want else '忘掉別的處室'), left == (M % (d, f'{d}3') if want else ''), left)
        fb = sw.evaluate("() => { const f = self.fetch; self.fetch = async () => new Response('<p>空</p>'); return ensureFullNewsCreateUrl(normalizeCreateUrl('https://www.x.tn.edu.tw'), '').finally(() => { self.fetch = f; }); }")
        check('偵測不到時改開全部公告頁，不猜編號', fb == 'https://www.x.tn.edu.tw/modules/school/index.php?op=all_news', fb)
        check('假冒網域會被拒絕', sw.evaluate("() => normalizeCreateUrl('https://eviltn.edu.tw') + normalizeCreateUrl('https://a.tn.edu.tw.evil.com') + normalizeCreateUrl('https://www.ltes.tyc.edu.tw')") == '')
        check('公文製作頁判斷只認台南網址', sw.evaluate(f"() => isEditorUrl('{EDITOR}') && !isEditorUrl('{LIST}') && !isEditorUrl('')"))

        # 5. 設定頁
        sw.evaluate("() => chrome.storage.local.set({ tnNext: '[教務處]測試主任', tnSendTo: '', tnAutoSend: true })")
        o = ctx.new_page()
        o.on('pageerror', lambda x: errs.append(str(x)))
        o.goto(f"chrome-extension://{sw.url.split('/')[2]}/options.html")
        o.wait_for_timeout(700)
        if o.locator('#tut-overlay.show').count():
            o.click('#tut-skip')
        check('設定頁標示台南版、隱藏未對接功能的選項', '台南各校通用版' in o.inner_text('#ed-label') and not o.locator('#btn-show-post').is_visible() and not o.locator('#allow-decision-send').is_visible() and o.locator('#btn-show-sign').is_visible())
        if SHOTS:
            o.screenshot(path=str(SHOTS / 'tn-options.png'))
        # 自動傳送的設定
        o.wait_for_function("() => /目前記住的是/.test(document.querySelector('#auto-mem').textContent)")
        check('有會辦的範本不列入自動傳送', '沒有範本符合' in o.inner_text('#auto-list'), o.inner_text('#auto-list'))
        o.click('#add-tpl')
        tpl = o.locator('#tpl-list .tpl').last
        tpl.locator('input').first.fill('結案')
        tpl.locator('textarea').fill('本案已知悉，結案歸檔')
        check('不含關鍵字就不自動', '沒有範本符合' in o.inner_text('#auto-list'))
        o.fill('#auto-kw', '公告周知、知悉')
        check('改關鍵字後立即列出會自動傳送的範本', '「結案」' in o.inner_text('#auto-list'), o.inner_text('#auto-list'))
        o.fill('#auto-to', '教務處')
        if SHOTS:
            o.locator('#auto-box').screenshot(path=str(SHOTS / 'tn-auto.png'))
        o.keyboard.press('Control+s')
        o.wait_for_function("() => /已儲存/.test(document.querySelector('#msg').textContent)")
        v = sw.evaluate("async () => chrome.storage.local.get(['gwConfig', 'tnSendTo', 'tnAutoSend'])")
        check('關鍵字存進設定，收件者另外存、不進設定檔', v['gwConfig']['autoKeywords'] == '公告周知、知悉' and v['tnSendTo'] == '教務處' and v['tnAutoSend'] is True and '教務處' not in str({k: x for k, x in v['gwConfig'].items() if k != 'office'}), v)
        o.fill('#auto-kw', '存')
        o.keyboard.press('Control+s')
        check('一個字的關鍵字不能存', '至少寫兩個字' in o.inner_text('#msg'), o.inner_text('#msg'))
        o.fill('#auto-kw', '')
        o.keyboard.press('Control+s')
        o.wait_for_function("() => /已儲存/.test(document.querySelector('#msg').textContent)")
        o.reload()
        o.wait_for_timeout(700)
        check('關鍵字清空後保持空白（全部手動）', o.input_value('#auto-kw') == '' and '沒有範本符合' in o.inner_text('#auto-list'))
        sw.evaluate("() => chrome.storage.local.get('gwConfig').then(({ gwConfig }) => chrome.storage.local.set({ gwConfig: { ...gwConfig, autoKeywords: '公告周知、知悉' } }))")
        p = ctx.new_page()
        p.goto(LIST)
        p.locator('.gw-btn.sign').first.click()
        p.wait_for_selector('.gw-signmenu')
        p.wait_for_timeout(300)
        check('清單選單標示哪些範本會自動傳送', p.locator('.gw-sm-tpl', has_text='結案').locator('.gw-sm-go').count() == 1 and p.locator('.gw-sm-tpl', has_text='出差研習').locator('.gw-sm-go').count() == 0)
        if SHOTS:
            p.screenshot(path=str(SHOTS / 'tn-menu-auto.png'))
    check('沒有程式錯誤', not errs, errs)
    ctx.close()

print('\n'.join(results))
sys.exit(0 if all(r.startswith('通過') for r in results) else 1)
