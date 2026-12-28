"""臺南市教育公告 → 校網、貼上文字 → 校網（真實 Chromium，網頁為模擬，內容皆為虛構）。
用法：python test/bulletin.py [截圖資料夾]
"""
import sys
import tempfile
import urllib.parse
from pathlib import Path
from playwright.sync_api import sync_playwright

EXT = str(Path(__file__).resolve().parent.parent / 'extension')
SHOTS = Path(sys.argv[1]) if len(sys.argv) > 1 else None
bad = 0


def check(name, ok, info=''):
    global bad
    bad += not ok
    print(('通過：' if ok else '失敗：') + name + ('' if ok else f'（{str(info)[:500]}）'))


BODY = ['說明：', '一、依示範大學115年12月22日示字第1號函辦理。', '二、課程資訊如下：', '(一)寒假營隊', '１、時間：116年1月21日（星期四）。',
        '２、報名方式：https://forms.gle/demoAAA', '３、報名日期：至2099年1月18日止。', '(二)線上課程', '(１)第一梯次', '三、洽詢：demo@example.edu.tw。']


def bulletin(public='O', body=None, title='轉知示範大學辦理「寒假營隊」，如說明，請查照。'):
    body = body or ''.join(f'<div>\n\t{x}</div>' for x in BODY) + '<p><a href="https://example.edu.tw/plan">活動網站</a></p>'
    names = ['函文.pdf', '寒假營隊計畫.pdf', '營隊海報.png', '壞掉.pdf']
    files = ''.join(f'<span><img src="x.gif"> <a id="lv_Bulletin_ctrl0_dl_Files_ctl0{i}_lb_File" class="detail01" '
                    f'href="javascript:__doPostBack(&#39;lv_Bulletin$ctrl0$dl_Files$ctl0{i}$lb_File&#39;,&#39;&#39;)">{n}</a></span>' for i, n in enumerate(names))
    return f'''<!doctype html><meta charset="utf-8"><title>瀏覽公告</title><form method="post" action="./ViewDetail.aspx?Bid=-1&amp;bbid=1" id="form1">
<input type="hidden" name="__EVENTTARGET" value=""><input type="hidden" name="__EVENTARGUMENT" value=""><input type="hidden" name="__VIEWSTATE" value="abc+/=">
<div id="pal_Detail"><div id="div_main"><table id="Table2">
<tr><td colspan="2"><span>教育局公告</span><span title="公告編號">300001</span></td></tr>
<tr><td>公告單位:示範科  </td><td>公告人:<span>王示範</span>99999</td></tr>
<tr><td>公告期間:2026/12/28~2098/01/08</td><td>發佈日:2026/12/28 14:18:04</td></tr>
<tr><td>簽收:不須簽收 <a>列印</a></td><td>公文文號:無</td></tr>
<tr><td colspan="2">附件:<span>{files}</span></td></tr>
<tr><td colspan="2">標題:<span>{title}</span></td></tr>
<tr><td colspan="2"><p></p>{body}<p></p><span>瀏覽人數:87</span></td></tr>
<tr><td colspan="2">受文單位:示範國小</td></tr></table>
<table id="gv_BrowserRule"><tr><th>對象</th><th>瀏覽</th><th>下載</th></tr><tr><td>教育人員</td><td>O</td><td>O</td></tr><tr><td>一般民眾</td><td>{public}</td><td>{public}</td></tr></table>
</div></div></form>'''


CREATE = '''<!doctype html><meta charset="utf-8"><title>示範國中</title><form id="myForm" action="index.php" onsubmit="window.sent=1;return false">
<input id="content_title" name="content_title"><input type="hidden" name="uid" value="7"><textarea id="editor_content"></textarea>
<input type="file" id="content_files" multiple><input id="floatingDisableTime"><button>儲存</button></form>'''
SCHOOL = 'https://www.demo.tn.edu.tw/modules/school/index.php?op=school_content_create&department_id=2&page_id=13&type=news'
PANEL = "document.querySelector('#gongwen-autofill-host').shadowRoot"

with sync_playwright() as pw, tempfile.TemporaryDirectory() as tmp:
    ctx = pw.chromium.launch_persistent_context(tmp, channel='chromium', headless=True, viewport={'width': 1200, 'height': 900},
                                                device_scale_factor=2 if SHOTS else 1,
                                                args=[f'--disable-extensions-except={EXT}', f'--load-extension={EXT}'])
    ctx.set_default_timeout(15000)
    page_html = {'v': bulletin()}
    posts = []

    def site(route):
        r = route.request
        if r.method != 'POST':
            return route.fulfill(content_type='text/html; charset=utf-8', body=page_html['v'])
        q = dict(urllib.parse.parse_qsl(r.post_data or ''))
        posts.append(q)
        i = int(q['__EVENTTARGET'].split('$ctl0')[1][0])
        if i == 3 or q.get('__VIEWSTATE') != 'abc+/=':
            return route.fulfill(content_type='text/html; charset=utf-8', body='請先登入')
        return route.fulfill(content_type='application/octet-stream', body=b'demo-file-%d' % i)
    ctx.route('https://bulletin.tn.edu.tw/**', site)
    ctx.route('https://www.demo.tn.edu.tw/**', lambda r: r.fulfill(content_type='text/html; charset=utf-8', body=CREATE))
    sw = ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event('serviceworker')
    sw.evaluate("(u) => chrome.storage.local.set({ officeChecked: true, createUrl: u, gwConfig: { version: 1, office: '教務處', title: '示範組長', createUrl: 'https://www.demo.tn.edu.tw' } })", SCHOOL)

    def send(clicks=1):
        p = ctx.new_page()
        p.goto('https://bulletin.tn.edu.tw/ViewDetail.aspx?Bid=-1&bbid=1')
        b = p.locator('#gw-bulletin button')
        with ctx.expect_page() as pg:
            for _ in range(clicks):
                b.click()
        s = pg.value
        s.wait_for_selector('#gongwen-autofill-host', state='attached')
        s.wait_for_function(f"() => {PANEL}.querySelector('#result').classList.contains('show')")
        return p, s

    p, s = send()
    v = lambda i: s.evaluate(f"(i) => {PANEL}.getElementById(i).value", i)
    status = lambda: s.evaluate(f"() => {PANEL}.getElementById('status').textContent")
    check('帶到教務處的新增公告頁', 'department_id=2&page_id=13' in s.url, s.url)
    check('標題去掉公文用語', v('title') == '示範大學辦理「寒假營隊」', v('title'))
    check('下架時間預設留空', v('disable') == '', v('disable'))
    s.locator('#gongwen-autofill-host #useDisable').click()
    check('按建議才填：取內文與公告期間較晚者', v('disable') == '2099-01-18 23:59:59', v('disable'))
    s.locator('#gongwen-autofill-host #disable').fill('')
    check('附件用原本的表單逐一下載', len(posts) == 4 and all(q['__VIEWSTATE'] == 'abc+/=' for q in posts), posts)
    check('沒下載成功的附件會提醒', '壞掉.pdf' in status(), status())
    p.wait_for_function("() => /壞掉/.test(document.querySelector('#gw-bulletin').shadowRoot.querySelector('.msg').textContent)")
    names = s.evaluate(f"() => [...{PANEL}.querySelectorAll('#files .row')].map((r) => [r.querySelector('input[type=text]').value, r.querySelector('input').checked])")
    check('函文預設不上傳，其他附件保留原名並勾選', names == [['函文.pdf', False], ['寒假營隊計畫.pdf', True], ['營隊海報.png', True]], names)
    check('無障礙：內文沒有問題，只提醒圖片附件', s.evaluate(f"() => {PANEL}.getElementById('a11y').textContent").strip().count('・') == 1 and '圖片檔' in s.evaluate(f"() => {PANEL}.getElementById('a11y').textContent"), s.evaluate(f"() => {PANEL}.getElementById('a11y').textContent"))
    if SHOTS:
        SHOTS.mkdir(parents=True, exist_ok=True)
        s.screenshot(path=str(SHOTS / 'bulletin-panel.png'))
        p.screenshot(path=str(SHOTS / 'bulletin-page.png'))
    with ctx.expect_page() as pv:
        s.locator('#gongwen-autofill-host #files .view-btn').nth(2).click()
    check('附件可在新分頁打開確認', pv.value.url.startswith('blob:'), pv.value.url)
    pv.value.close()
    # 之後再拖入的檔案是附件，改過的標題不會不見
    s.evaluate(f"() => {{ {PANEL}.getElementById('title').value = '我改過的標題'; }}")
    s.locator('#gongwen-autofill-host #file').set_input_files([{'name': '補上的附件.png', 'mimeType': 'image/png', 'buffer': b'x'}])
    s.wait_for_function(f"() => {PANEL}.querySelectorAll('#files .row').length === 4")
    check('補拖附件：保留已改的標題', v('title') == '我改過的標題')
    s.locator('#gongwen-autofill-host #fill').click()
    s.wait_for_function("() => document.querySelector('#editor_content').value")
    html = s.evaluate("() => document.querySelector('#editor_content').value")
    check('內文帶入並轉成連結', all(x in html for x in ('依示範大學', 'href="https://forms.gle/demoAAA"', '>活動網站</a>', '(１) 第一梯次')), html)
    check('不帶簽收、人數、受文單位、公告人', not any(x in html for x in ('瀏覽人數', '示範國小', '王示範', '99999', '簽收')), html)
    check('附件填入表單', s.evaluate("() => [...document.querySelector('#content_files').files].map((f) => f.name)") == ['寒假營隊計畫.pdf', '營隊海報.png', '補上的附件.png'])
    check('不填下架時間，表單維持空白', s.input_value('#floatingDisableTime') == '')
    check('只填表單、沒有送出', s.evaluate('window.sent') is None and s.input_value('#content_title') == '我改過的標題')
    s.close(); p.close()

    page_html['v'] = bulletin(public='X', body='<table><tr><td>時間</td><td>1月</td></tr></table>')
    p = ctx.new_page()
    p.goto('https://bulletin.tn.edu.tw/ViewDetail.aspx?Bid=-1&bbid=1')
    n = len(ctx.pages)
    p.locator('#gw-bulletin button').click()
    check('不開放一般民眾的公告先提醒', '不開放一般民眾瀏覽' in p.locator('#gw-bulletin .msg').inner_text() and len(ctx.pages) == n)
    p.close()
    p, s = send(2)
    check('內文有表格時提醒對照', '表格或圖片' in status(), status())
    s.close(); p.close()

    # 登入後的頁面：網址不同、放在框架裡、只開放教育人員
    page_html['v'] = bulletin('X', '<p>說明：</p><p>一、示範平台第7期題目已上架完成。</p><p>二、檢附書單1份。</p>', '本市示範平台第7期新書題目已上架完成，詳如說明，請查照。')
    inner = page_html['v']
    ctx.route('https://bulletin.tn.edu.tw/Frame.aspx', lambda r: r.fulfill(content_type='text/html; charset=utf-8', body='<iframe src="/School/Other.aspx?id=1" style="width:1000px;height:800px"></iframe>'))
    ctx.route('https://bulletin.tn.edu.tw/School/Other.aspx?id=1', lambda r: r.fulfill(content_type='text/html; charset=utf-8', body=inner))
    p = ctx.new_page()
    p.goto('https://bulletin.tn.edu.tw/Frame.aspx')
    b = p.frame_locator('iframe').locator('#gw-bulletin button')
    b.click()
    with ctx.expect_page() as pg:
        b.click()
    s = pg.value
    s.wait_for_selector('#gongwen-autofill-host', state='attached')
    s.wait_for_function(f"() => {PANEL}.querySelector('#result').classList.contains('show')")
    check('登入後的公告頁：標題', v('title') == '臺南市示範平台第7期新書題目已上架完成', v('title'))
    s.close(); p.close()

    # 備用做法：在公告頁全選複製，貼進面板
    p = ctx.new_page()
    p.goto('https://bulletin.tn.edu.tw/School/Other.aspx?id=1')
    whole = p.evaluate("() => { const h = document.querySelector('#gw-bulletin'); h && h.remove(); return document.body.innerText; }")
    p.close()
    s = ctx.new_page()
    s.goto(SCHOOL)
    s.locator('#gongwen-autofill-host #launcher').click()
    s.locator('#gongwen-autofill-host #textBox summary').click()
    s.locator('#gongwen-autofill-host #pasteText').fill(whole)
    s.locator('#gongwen-autofill-host #useText').click()
    s.wait_for_function(f"() => {PANEL}.querySelector('#result').classList.contains('show')")
    s.locator('#gongwen-autofill-host #fill').click()
    s.wait_for_function("() => document.querySelector('#editor_content').value")
    html = s.evaluate("() => document.querySelector('#editor_content').value")
    check('整頁複製貼上：只留標題與說明', '第7期新書題目已上架完成' in v('title') and '檢附書單1份' in html and not any(x in html for x in ('瀏覽人數', '受文單位', '王示範', '公告期間', '教育人員')), v('title') + html)
    s.close()

    # 貼上文字
    s = ctx.new_page()
    s.goto(SCHOOL)
    s.locator('#gongwen-autofill-host #launcher').click()
    s.locator('#gongwen-autofill-host #textBox summary').click()
    s.locator('#gongwen-autofill-host #pasteText').fill('寒假作業說明\n一、國文：閱讀心得\n二、報名：https://forms.gle/demoBBB')
    if SHOTS:
        s.screenshot(path=str(SHOTS / 'paste.png'))
    s.locator('#gongwen-autofill-host #useText').click()
    s.wait_for_function(f"() => {PANEL}.querySelector('#result').classList.contains('show')")
    check('貼上文字：第一行當標題', v('title') == '寒假作業說明', v('title'))
    s.locator('#gongwen-autofill-host #file').set_input_files([{'name': '作業單.png', 'mimeType': 'image/png', 'buffer': b'x'}])
    s.wait_for_function(f"() => {PANEL}.querySelectorAll('#files .row').length === 1")
    s.locator('#gongwen-autofill-host #fill').click()
    s.wait_for_function("() => document.querySelector('#editor_content').value")
    html = s.evaluate("() => document.querySelector('#editor_content').value")
    check('貼上文字：條列與連結', '<li>一、國文：閱讀心得</li>' in html and '>報名</a>' in html, html)
    check('貼上文字：附件', s.evaluate("() => document.querySelector('#content_files').files.length") == 1)
    s.close()

    # 貼上原始碼（以前要貼到 Monica 處理的內容）
    s = ctx.new_page()
    s.goto(SCHOOL)
    s.locator('#gongwen-autofill-host #launcher').click()
    s.locator('#gongwen-autofill-host #textBox summary').click()
    src = ('<h1>校慶活動</h1><p style="color:#ccc"><font size="5">活動時間：2099年3月1日</font></p><p>&nbsp;</p>'
           '<p>報名請<a href="https://forms.gle/demoCCC" target="_blank">點此</a></p><p><a href="https://example.edu.tw/x">https://example.edu.tw/x</a></p>'
           '<ul><li>帶水壺</li><li>穿運動服</li></ul><table><tr><td>時間</td><td>地點</td></tr></table>')
    s.locator('#gongwen-autofill-host #pasteText').fill(src)
    s.locator('#gongwen-autofill-host #useText').click()
    s.wait_for_function(f"() => {PANEL}.querySelector('#result').classList.contains('show')")
    a11y = s.evaluate(f"() => [{PANEL}.getElementById('a11y').className, {PANEL}.getElementById('a11y').textContent]")
    s.locator('#gongwen-autofill-host #fill').click()
    s.wait_for_function("() => document.querySelector('#editor_content').value")
    html = s.evaluate("() => document.querySelector('#editor_content').value")
    print(html)
    check('貼原始碼：無障礙檢查通過', a11y[0] == 'a11y good', a11y)
    check('貼原始碼：連結保留、淘汰語法清掉', html.count('<a ') == 2 and '>點此<' not in html and not any(x in html for x in ('<font', '<h1', 'color', '<table')), html)
    check('貼原始碼：表格有提醒', '表格或圖片' in s.evaluate(f"() => {PANEL}.getElementById('status').textContent"))
    ctx.close()
sys.exit(1 if bad else 0)
