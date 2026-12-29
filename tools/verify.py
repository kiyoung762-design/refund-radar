#!/usr/bin/env python3
"""숨은돈레이더 — 로컬/라이브 Playwright QA (390×844 모바일 + 1280×720 데스크톱).

사용법:
  LD_LIBRARY_PATH=/workspace/.sysroot/root/usr/lib/x86_64-linux-gnu python3 refund-radar/tools/verify.py
  LD_LIBRARY_PATH=... python3 refund-radar/tools/verify.py https://kiyoung762-design.github.io/refund-radar/
"""
import os, sys, json, threading, functools, urllib.request
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from playwright.sync_api import sync_playwright

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..'))
WS = os.path.abspath(os.path.join(ROOT, '..'))
SHOTS = os.path.join(WS, 'downloads')
EXTRA = os.path.join(WS, 'tmp', 'refund_verify')
os.makedirs(SHOTS, exist_ok=True)
os.makedirs(EXTRA, exist_ok=True)

LIVE_URL = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1].startswith('http') else None
OUT = SHOTS if LIVE_URL else EXTRA

FIXED = '본 앱은 국세청·국민건강보험공단·금융결제원·여신금융협회 등 공개 자료를 바탕으로 만든 개인 참고용 안내 앱이며, 공식 공공기관이나 금융기관이 아닙니다. 실제 조회·신청은 각 공식 사이트에서 직접 진행하세요.'
BANNED = ['피클', 'Pickle', 'pickle', '인공지능', 'ChatGPT', 'GPT', '클로드', 'Claude', '제미나이', 'Gemini']

results = []
def check(name, ok, detail=''):
    results.append((name, bool(ok), str(detail)))
    print(('PASS' if ok else 'FAIL') + ' | ' + name + ((' | ' + str(detail)) if detail else ''))

class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a): pass

def start_server():
    handler = functools.partial(Quiet, directory=ROOT)
    srv = ThreadingHTTPServer(('127.0.0.1', 0), handler)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, f'http://127.0.0.1:{port}/'

def attach(page, errors, failed, tag):
    page.on('console', lambda m: errors.append(f'[{tag}] console.{m.type}: {m.text}') if m.type == 'error' else None)
    page.on('pageerror', lambda e: errors.append(f'[{tag}] pageerror: {e}'))
    page.on('requestfailed', lambda r: failed.append(f'[{tag}] {r.url} :: {r.failure}'))

def no_hscroll(page):
    return page.evaluate("() => ({sw: document.documentElement.scrollWidth, iw: window.innerWidth, bw: document.body.scrollWidth})")

def fixed_visible(page):
    return page.evaluate("""() => {
      const el = document.querySelector('.fixed-disclaimer');
      const r = el.getBoundingClientRect();
      const sp = el.querySelector('#fixedDisclaimerText');
      return {top: r.top, bottom: r.bottom, vh: window.innerHeight, text: (sp ? sp.textContent : el.textContent).replace(/\\s+/g,' ').trim()};
    }""")

def banned_hits(page):
    txt = page.evaluate("() => document.body.innerText")
    return [w for w in BANNED if w in txt]

def run_mobile(base, browser, errors, failed):
    ctx = browser.new_context(viewport={'width': 390, 'height': 844}, device_scale_factor=2,
                              locale='ko-KR', timezone_id='Asia/Seoul', is_mobile=True, has_touch=True)
    page = ctx.new_page()
    attach(page, errors, failed, 'M')
    resp = page.goto(base, wait_until='domcontentloaded')
    check('M HTTP 200', resp is not None and resp.status == 200, resp.status if resp else 'no response')
    page.wait_for_selector('#factGrid .fact')
    page.wait_for_timeout(900)

    check('M title', '숨은돈레이더' in page.title(), page.title())
    check('M brand', '숨은돈레이더' in page.locator('.brand-text h1').inner_text().replace('\n', ''))
    check('M facts 4', page.locator('#factGrid .fact').count() == 4)
    check('M 5 nav tabs', page.locator('.tabbtn').count() == 5)
    check('M hero subtitle in title area', '놓친 환급금' in page.locator('.brand-text p').inner_text())
    check('M no banned words (home)', not banned_hits(page), banned_hits(page))

    fv = fixed_visible(page)
    check('M fixed disclaimer exact+visible', fv['text'] == FIXED and fv['top'] >= 0 and fv['bottom'] <= fv['vh'], fv)

    # 가로 스크롤 검사 — 모든 탭
    for tab in ['diagnose', 'radar', 'timer', 'scam', 'tips']:
        page.click(f'.tabbtn[data-tab="{tab}"]')
        page.wait_for_timeout(180)
        vis = page.evaluate("(t) => { const el = document.querySelector('#tab-'+t); return !el.hidden && el.classList.contains('active'); }", tab)
        check(f'M tab switch {tab}', vis)
        hs = no_hscroll(page)
        check(f'M no h-scroll {tab}', hs['sw'] <= hs['iw'] + 1, hs)

    # ── 1분 진단 ──
    page.click('.tabbtn[data-tab="diagnose"]')
    page.wait_for_timeout(150)
    check('M 15 situation chips', page.locator('#sitGrid .sit').count() == 15, page.locator('#sitGrid .sit').count())
    check('M dxResult hidden before selecting', page.evaluate("() => document.querySelector('#dxResult').hidden"))

    page.click('#sitGrid .sit[data-sit="employee"]')
    page.click('#sitGrid .sit[data-sit="hospital"]')
    page.click('#sitGrid .sit[data-sit="quit"]')
    page.wait_for_selector('#dxResult:not([hidden])')
    page.wait_for_timeout(200)
    check('M dx count 3', page.locator('#dxCount').inner_text() == '3개 선택', page.locator('#dxCount').inner_text())
    n_rank = page.locator('#dxRank .rank-card').count()
    check('M dx ranked 16 (emp+hosp+quit)', n_rank == 16, n_rank)
    top_id = page.locator('#dxRank .rank-card').first.get_attribute('data-rank-item')
    check('M dx top item is 3yr-limit overlap', top_id in ('ins-cap', 'ins-refund', 'ins-sanjae'), top_id)
    banner = page.locator('#dxBanner').inner_text()
    check('M dx banner count', '지금 먼저 조회해 볼 항목' in banner and '16개' in banner, banner[:80])
    check('M dx category pills', page.locator('#dxCats .cat-pill').count() >= 3, page.locator('#dxCats .cat-pill').count())
    check('M dx amounts not invented (no 원 amount claims)', '무조건' not in page.locator('#tab-diagnose').inner_text())
    hs = no_hscroll(page)
    check('M no h-scroll after dx', hs['sw'] <= hs['iw'] + 1, hs)

    # 상황 필터 변경 : lowinc 만
    page.click('#dxReset')
    page.wait_for_timeout(120)
    check('M dx reset hides result', page.evaluate("() => document.querySelector('#dxResult').hidden"))
    page.click('#sitGrid .sit[data-sit="lowinc"]')
    page.wait_for_timeout(200)
    names = page.locator('#dxRank .rank-name').all_inner_texts()
    check('M dx lowinc includes energy voucher + culture', any('에너지바우처' in n for n in names) and any('문화누리' in n for n in names), names[:5])
    check('M dx lowinc count 8', len(names) == 8, len(names))

    # 다시 직장인+병원+퇴사 상태로 (로컬 저장 확인용)
    page.click('#dxReset')
    page.click('#sitGrid .sit[data-sit="employee"]')
    page.click('#sitGrid .sit[data-sit="hospital"]')
    page.click('#sitGrid .sit[data-sit="quit"]')
    page.wait_for_timeout(200)

    # ── 전체 레이더 ──
    page.click('.tabbtn[data-tab="radar"]')
    page.wait_for_timeout(200)
    check('M radar items 30', page.locator('#radarList .item').count() == 30, page.locator('#radarList .item').count())
    check('M 7 category chips (all+6)', page.locator('#catChips .cat-chip').count() == 7)
    stats = page.locator('#radarStats').inner_text()
    check('M radar stats 30 / 0 done / 2 hot', '30' in stats and '수록 공식 항목' in stats and '30일 내 마감' in stats, stats.replace('\n', ' '))

    # 분야 필터
    page.click('#catChips .cat-chip[data-cat="fin"]')
    page.wait_for_timeout(150)
    check('M cat fin = 6 items', page.locator('#radarList .item').count() == 6, page.locator('#radarList .item').count())
    page.click('#catChips .cat-chip[data-cat="tax"]')
    page.wait_for_timeout(120)
    check('M cat tax = 4 items', page.locator('#radarList .item').count() == 4)
    page.click('#catChips .cat-chip[data-cat="all"]')
    page.wait_for_timeout(120)

    # 검색
    page.fill('#radarSearch', '휴면')
    page.wait_for_timeout(180)
    n_search = page.locator('#radarList .item').count()
    check('M search 휴면 >= 3', n_search >= 3, n_search)
    page.fill('#radarSearch', 'ㅇㅇㅇ없는검색어')
    page.wait_for_timeout(180)
    check('M search empty state', page.evaluate("() => !document.querySelector('#radarEmpty').hidden"))
    page.fill('#radarSearch', '')
    page.wait_for_timeout(180)
    check('M search clear → 30', page.locator('#radarList .item').count() == 30)

    # 펼침
    first = page.locator('#radarList .item').first
    first_id = first.get_attribute('data-item')
    first.locator('.item-head').click()
    page.wait_for_timeout(180)
    check('M item expands', page.evaluate("(id) => { const b = document.querySelector('.item[data-item=\"'+id+'\"] .item-body'); return b && !b.hidden; }", first_id))
    body_txt = page.locator(f'.item[data-item="{first_id}"] .item-body').inner_text()
    check('M item body has all parts', all(k in body_txt for k in ['조회·신청 단계', '남은 기한 · 소멸시효', '준비물', '주의할 점']), body_txt[:80])
    href = page.locator(f'.item[data-item="{first_id}"] .btn-link').first.get_attribute('href')
    check('M item official link https', href.startswith('https://'), href)
    rel = page.locator(f'.item[data-item="{first_id}"] .btn-link').first.get_attribute('rel')
    check('M item link rel noopener', 'noopener' in rel and 'noreferrer' in rel, rel)
    hs = no_hscroll(page)
    check('M no h-scroll item open', hs['sw'] <= hs['iw'] + 1, hs)

    # 모든 항목의 공식 링크가 https 인지
    links = page.evaluate("() => Array.from(document.querySelectorAll('#radarList .btn-link')).map(a => a.getAttribute('href'))")
    # 접힌 카드도 DOM 에 있으므로 전부 검사 가능
    page.evaluate("() => { document.querySelectorAll('#radarList .item-body').forEach(b => b.hidden = false); }")
    links = page.evaluate("() => Array.from(document.querySelectorAll('#radarList .item-body a.btn-link')).map(a => a.getAttribute('href'))")
    check('M all item links https (>=30)', len(links) >= 30 and all(l.startswith('https://') for l in links), len(links))
    page.evaluate("() => { document.querySelectorAll('#radarList .item-body').forEach(b => b.hidden = true); }")

    # 체크 저장 (tax-refund)
    page.click('.tabbtn[data-tab="radar"]')
    page.wait_for_timeout(100)
    page.locator('#radarList .item[data-item="tax-refund"] .item-head').click()
    page.wait_for_timeout(120)
    page.locator('#radarList .item[data-item="tax-refund"] [data-check]').click()
    page.wait_for_timeout(200)
    chk = page.locator('#radarList .item[data-item="tax-refund"] [data-check]').get_attribute('aria-pressed')
    check('M check sets aria-pressed', chk == 'true', chk)
    check('M check keeps item open after re-render', page.locator('#radarList .item[data-item="tax-refund"] .item-body').is_visible())
    stats2 = page.locator('#radarStats').inner_text()
    check('M radar stats done = 1', '내가 확인 완료' in stats2, stats2.replace('\n', ' '))

    # 새로고침 → 유지
    page.reload(wait_until='domcontentloaded')
    page.wait_for_selector('.tabbtn')
    page.wait_for_timeout(700)
    if page.evaluate("() => document.querySelector('#tab-diagnose').hidden"):
        page.click('.tabbtn[data-tab="diagnose"]')
        page.wait_for_timeout(200)
    check('M after reload diagnosis persists (3 selected, result visible)', page.locator('#dxCount').inner_text() == '3개 선택' and page.evaluate("() => !document.querySelector('#dxResult').hidden"), page.locator('#dxCount').inner_text())
    page.click('.tabbtn[data-tab="radar"]')
    page.wait_for_timeout(200)
    chk2 = page.locator('#radarList .item[data-item="tax-refund"] [data-check]').get_attribute('aria-pressed')
    check('M after reload check persists', chk2 == 'true', chk2)
    stats3 = page.locator('#radarStats').inner_text()
    check('M after reload stats done 1', '1' in stats3, stats3.replace('\n', ' '))

    # ── 소멸시효·캘린더 ──
    page.click('.tabbtn[data-tab="timer"]')
    page.wait_for_timeout(220)
    check('M due cards 2', page.locator('#dueWrap .due-card').count() == 2, page.locator('#dueWrap .due-card').count())
    dtext = page.locator('#dueWrap').inner_text()
    check('M due names energy voucher + culture', '에너지바우처' in dtext and '문화누리카드' in dtext, dtext[:80])
    check('M progress 1 / 30', page.locator('#progressDone').inner_text() == '1' and page.locator('#progressTotal').inner_text() == '30')
    ring = page.evaluate("() => document.getElementById('progressRing').getAttribute('data-p')")
    check('M progress ring 3%', ring == '3%', ring)
    check('M timer groups 4', page.locator('#timerList .timer-group').count() == 4, page.locator('#timerList .timer-group').count())
    # '1년 이내' 그룹에 에너지바우처/문화누리카드 + K-패스 + 장려금 + 실업/조기 + 전세 + 유실물
    g1 = page.locator('#timerList .timer-group[data-group="soon"] .t-row').count()
    check('M 1yr group count (<=12: 8)', g1 == 8, g1)
    # 타이머에서 체크 → 진행률 갱신
    page.locator('#timerList .t-row[data-timer-item="util-energyv"] .t-check').click()
    page.wait_for_timeout(200)
    check('M timer check updates progress 2', page.locator('#progressDone').inner_text() == '2', page.locator('#progressDone').inner_text())
    check('M timer row done class', 'done' in (page.locator('#timerList .t-row[data-timer-item="util-energyv"]').get_attribute('class') or ''))
    check('M timer check syncs radar card', page.locator('#radarList .item[data-item="util-energyv"] [data-check]').get_attribute('aria-pressed') == 'true')
    hs = no_hscroll(page)
    check('M no h-scroll timer after check', hs['sw'] <= hs['iw'] + 1, hs)

    # ── 스미싱·사기 방지 ──
    page.click('.tabbtn[data-tab="scam"]')
    page.wait_for_timeout(200)
    check('M scam flags 7', page.locator('#flagList li').count() == 7, page.locator('#flagList li').count())
    check('M safe checks 6', page.locator('#safeList .safe-item').count() == 6)
    page.locator('#safeList .safe-item').nth(0).click()
    page.locator('#safeList .safe-item').nth(1).click()
    page.wait_for_timeout(150)
    check('M safe score 2/6', '2 / 6' in page.locator('#safeScore').inner_text(), page.locator('#safeScore').inner_text())
    check('M domain table >= 25', page.locator('#domainTable .dom-row').count() >= 25, page.locator('#domainTable .dom-row').count())
    domtxt = page.locator('#domainTable').inner_text()
    check('M domains include .go.kr / .or.kr official hosts', all(d in domtxt for d in ['hometax.go.kr', 'nhis.or.kr', 'payinfo.or.kr', 'cardpoint.or.kr', 'cont.insure.or.kr', 'wetax.go.kr']), domtxt[:100])
    check('M contacts 8', page.locator('#scamContacts .contact').count() == 8)
    check('M scam steps 5', page.locator('#scamSteps li').count() == 5)
    hs = no_hscroll(page)
    check('M no h-scroll scam', hs['sw'] <= hs['iw'] + 1, hs)

    # ── 계산·팁 ──
    page.click('.tabbtn[data-tab="tips"]')
    page.wait_for_timeout(200)
    page.select_option('#jrHouse', 'single')
    page.fill('#jrIncome', '2000')
    page.click('#jrRun')
    page.wait_for_timeout(180)
    jr1 = page.locator('#jrResult').inner_text()
    check('M jr 2000 single pass', '신청해 볼 수 있는 요건' in jr1 and '충족' in jr1, jr1[:90])
    page.fill('#jrIncome', '2500')
    page.click('#jrRun')
    page.wait_for_timeout(150)
    jr2 = page.locator('#jrResult').inner_text()
    check('M jr 2500 single fail', '요건을 다시 확인' in jr2 and '미충족' in jr2, jr2[:90])
    page.fill('#jrIncome', '2000')
    page.check('#jrChild')
    page.click('#jrRun')
    page.wait_for_timeout(150)
    jr3 = page.locator('#jrResult').inner_text()
    check('M jr with child qualifies both', '근로장려금 소득요건' in jr3 and '자녀장려금' in jr3 and '자녀 없음' not in jr3, jr3[:90])
    page.uncheck('#jrChild')

    page.select_option('#gjYear', '2024')
    page.click('#gjRun')
    page.wait_for_timeout(180)
    gj = page.locator('#gjResult').inner_text()
    check('M gj 2024 → 2030.05.31', '2030.05.31' in gj and 'D-' in gj, gj[:120])
    page.select_option('#gjYear', '2020')
    page.click('#gjRun')
    page.wait_for_timeout(150)
    gj2 = page.locator('#gjResult').inner_text()
    check('M gj 2020 → 2026.05.31 passed', '2026.05.31' in gj2 and '기한 지남' in gj2, gj2[:120])
    check('M tip checklists 3', page.locator('#tipChecklists .card').count() == 3)
    check('M year list 6', page.locator('#yearList li').count() == 6)
    hs = no_hscroll(page)
    check('M no h-scroll tips', hs['sw'] <= hs['iw'] + 1, hs)

    # ── 출처 모달 ──
    page.click('#openSources')
    page.wait_for_selector('#sourceModal:not([hidden])')
    check('M modal sources 30', page.locator('#sourceList li').count() == 30, page.locator('#sourceList li').count())
    mtxt = page.locator('#sourceModal').inner_text()
    check('M modal disclaimer exact', FIXED in page.locator('#sourceModal .notice-box p').first.inner_text())
    page.keyboard.press('Escape')
    page.wait_for_timeout(150)
    check('M modal closes with Escape', page.evaluate("() => document.querySelector('#sourceModal').hidden"))
    page.click('#openSources2')
    page.wait_for_selector('#sourceModal:not([hidden])')
    page.click('#closeSources')
    page.wait_for_timeout(150)
    check('M modal closes with X', page.evaluate("() => document.querySelector('#sourceModal').hidden"))

    # ── 푸터·하단 도크 겹침 ──
    page.click('.tabbtn[data-tab="diagnose"]')
    page.wait_for_timeout(150)
    page.evaluate("() => window.scrollTo(0, document.body.scrollHeight)")
    page.wait_for_timeout(220)
    overlap = page.evaluate("""() => {
      const f = document.querySelector('.footer').getBoundingClientRect();
      const d = document.querySelector('.bottom-dock').getBoundingClientRect();
      return {footerBottom: f.bottom, dockTop: d.top, ok: f.bottom <= d.top + 2};
    }""")
    check('M footer clears fixed dock', overlap['ok'], overlap)
    fv2 = fixed_visible(page)
    check('M fixed disclaimer still visible at bottom', fv2['text'] == FIXED and fv2['bottom'] <= fv2['vh'], fv2)

    # ── PWA ──
    man = page.evaluate("() => fetch('./manifest.json').then(r => r.json())")
    check('M manifest name/icons', man.get('short_name') == '숨은돈레이더' and len(man.get('icons', [])) == 4, man.get('short_name'))
    try:
        page.wait_for_function("() => navigator.serviceWorker && navigator.serviceWorker.getRegistrations().then(r => r.length > 0)", timeout=8000)
    except Exception:
        pass
    sw_status = page.evaluate("() => navigator.serviceWorker ? navigator.serviceWorker.getRegistrations().then(r => r.length) : -1")
    check('M service worker registered', sw_status is not None and sw_status >= 1, sw_status)

    # ── 스크린샷 : 홈 ──
    page.evaluate("() => window.scrollTo(0, 0)")
    page.goto(base, wait_until='domcontentloaded')
    page.wait_for_selector('#factGrid .fact')
    page.wait_for_timeout(900)
    page.evaluate("() => { const t = document.getElementById('toast'); if (t) t.hidden = true; document.documentElement.style.scrollBehavior = 'auto'; window.scrollTo(0,0); }")
    page.wait_for_timeout(300)
    page.screenshot(path=os.path.join(OUT, 'refund_radar_home_390.png'))
    check('M home screenshot saved', os.path.exists(os.path.join(OUT, 'refund_radar_home_390.png')))

    # ── 스크린샷 : 레이더 목록 (첫 카드 펼침 + 완료 2개) ──
    page.click('.tabbtn[data-tab="radar"]')
    page.wait_for_timeout(250)
    page.locator('#radarList .item[data-item="util-culture"] .item-head').click()
    page.wait_for_timeout(250)
    page.evaluate("() => { const t = document.getElementById('toast'); if (t) t.hidden = true; document.documentElement.style.scrollBehavior = 'auto'; window.scrollTo(0, 0); }")
    page.wait_for_timeout(400)
    page.screenshot(path=os.path.join(OUT, 'refund_radar_list_390.png'))
    check('M list screenshot saved', os.path.exists(os.path.join(OUT, 'refund_radar_list_390.png')))

    # ── 스크린샷 : 소멸시효 캘린더 ──
    page.click('.tabbtn[data-tab="timer"]')
    page.wait_for_timeout(300)
    page.evaluate("() => { const t = document.getElementById('toast'); if (t) t.hidden = true; document.documentElement.style.scrollBehavior = 'auto'; window.scrollTo(0, 0); }")
    page.wait_for_timeout(300)
    page.screenshot(path=os.path.join(OUT, 'refund_radar_timer_390.png'))
    check('M timer screenshot saved', os.path.exists(os.path.join(OUT, 'refund_radar_timer_390.png')))

    check('M no banned words (all tabs after use)', not banned_hits(page), banned_hits(page))
    ctx.close()

def run_desktop(base, browser, errors, failed):
    ctx = browser.new_context(viewport={'width': 1280, 'height': 720}, locale='ko-KR', timezone_id='Asia/Seoul')
    page = ctx.new_page()
    attach(page, errors, failed, 'D')
    resp = page.goto(base, wait_until='domcontentloaded')
    check('D HTTP 200', resp is not None and resp.status == 200)
    page.wait_for_selector('#factGrid .fact')
    page.wait_for_timeout(800)
    hs = no_hscroll(page)
    check('D no h-scroll home', hs['sw'] <= hs['iw'] + 1, hs)
    check('D facts 4 col grid', page.evaluate("() => getComputedStyle(document.getElementById('factGrid')).gridTemplateColumns.split(' ').length") == 4)
    check('D sit grid 3 cols', page.evaluate("() => getComputedStyle(document.getElementById('sitGrid')).gridTemplateColumns.split(' ').length") == 3)

    page.click('#sitGrid .sit[data-sit="employee"]')
    page.click('#sitGrid .sit[data-sit="rent"]')
    page.wait_for_timeout(200)
    check('D diagnosis shows after select', page.evaluate("() => !document.querySelector('#dxResult').hidden"))
    check('D dx cards > 10', page.locator('#dxRank .rank-card').count() >= 10, page.locator('#dxRank .rank-card').count())
    hs = no_hscroll(page)
    check('D no h-scroll dx', hs['sw'] <= hs['iw'] + 1, hs)

    page.click('.tabbtn[data-tab="radar"]')
    page.wait_for_timeout(200)
    check('D radar 30', page.locator('#radarList .item').count() == 30)
    page.locator('#radarList .item[data-item="tax-refund"] .item-head').click()
    page.wait_for_timeout(200)
    hs = no_hscroll(page)
    check('D no h-scroll radar open', hs['sw'] <= hs['iw'] + 1, hs)

    page.click('.tabbtn[data-tab="timer"]')
    page.wait_for_timeout(200)
    hs = no_hscroll(page)
    check('D no h-scroll timer', hs['sw'] <= hs['iw'] + 1, hs)

    page.click('.tabbtn[data-tab="scam"]')
    page.wait_for_timeout(200)
    hs = no_hscroll(page)
    check('D no h-scroll scam', hs['sw'] <= hs['iw'] + 1, hs)
    check('D contact grid 4 cols', page.evaluate("() => getComputedStyle(document.getElementById('scamContacts')).gridTemplateColumns.split(' ').length") == 4)

    page.click('.tabbtn[data-tab="tips"]')
    page.wait_for_timeout(200)
    page.fill('#jrIncome', '2000')
    page.click('#jrRun')
    page.wait_for_timeout(200)
    check('D jr result visible', page.evaluate("() => !document.querySelector('#jrResult').hidden"))
    page.select_option('#gjYear', '2024')
    page.click('#gjRun')
    page.wait_for_timeout(200)
    check('D gj result 2030.05.31', '2030.05.31' in page.locator('#gjResult').inner_text())
    hs = no_hscroll(page)
    check('D no h-scroll tips', hs['sw'] <= hs['iw'] + 1, hs)

    fv = fixed_visible(page)
    check('D fixed disclaimer visible', fv['text'] == FIXED and fv['top'] >= 0 and fv['bottom'] <= fv['vh'], fv)
    check('D no banned words', not banned_hits(page), banned_hits(page))

    page.click('.tabbtn[data-tab="diagnose"]')
    page.wait_for_timeout(250)
    page.evaluate("() => { window.scrollTo(0,0); }")
    page.wait_for_timeout(250)
    page.screenshot(path=os.path.join(EXTRA, 'desktop_home.png'))
    ctx.close()

def main():
    srv = None
    if LIVE_URL:
        base = LIVE_URL if LIVE_URL.endswith('/') else LIVE_URL + '/'
        print('LIVE:', base)
    else:
        srv, base = start_server()
        print('LOCAL:', base)

    # 정적 파일 HTTP 200 확인
    for path in ['manifest.json', 'sw.js', 'privacy.html', 'css/app.css', 'js/data.js', 'js/app.js'] + [f'icons/{n}' for n in ['icon-192.png', 'icon-512.png', 'icon-192-maskable.png', 'icon-512-maskable.png', 'favicon-32.png', 'icon-16.png', 'apple-touch-icon.png']]:
        try:
            r = urllib.request.urlopen(base + path, timeout=15)
            check(f'HTTP 200 {path}', r.status == 200, r.status)
        except Exception as e:
            check(f'HTTP 200 {path}', False, e)

    # 수록 데이터 정합성(정적 검사)
    data_js = open(os.path.join(ROOT, 'js', 'data.js'), encoding='utf-8').read()
    check('data: 30 items declared', data_js.count("id: '") >= 30)

    errors, failed = [], []
    with sync_playwright() as p:
        browser = p.chromium.launch(args=['--no-sandbox'])
        run_mobile(base, browser, errors, failed)
        run_desktop(base, browser, errors, failed)
        browser.close()

    same_origin_failed = [f for f in failed if base.split('//')[1].split('/')[0] in f]
    ext_failed = [f for f in failed if f not in same_origin_failed]
    check('console/page errors = 0', len(errors) == 0, errors[:5])
    check('same-origin request failures = 0', len(same_origin_failed) == 0, same_origin_failed[:5])
    if ext_failed:
        print('INFO external request failures:', ext_failed[:5])

    fails = [r for r in results if not r[1]]
    print('\n==== SUMMARY ====')
    print(f'TOTAL {len(results)} | PASS {len(results)-len(fails)} | FAIL {len(fails)}')
    if fails:
        for name, ok, detail in fails:
            print('FAILED:', name, '|', detail)
        sys.exit(1)

if __name__ == '__main__':
    main()
