/* 숨은돈레이더 — 앱 로직 (1분 진단 · 전체 레이더 · 소멸시효 · 사기 방지 · 계산·팁) */
(function () {
  'use strict';

  var D = window.RR_DATA;
  var STORE_KEY = 'refundRadar.v1';
  var ITEMS = D.items;
  var ITEM_BY_ID = {};
  ITEMS.forEach(function (it) { ITEM_BY_ID[it.id] = it; });
  var CAT_BY_ID = {};
  D.categories.forEach(function (c) { CAT_BY_ID[c.id] = c; });
  var SIT_BY_ID = {};
  D.situations.forEach(function (s) { SIT_BY_ID[s.id] = s; });

  /* ───────── 상태 ───────── */
  var state = {
    tab: 'diagnose',
    checked: {},      // itemId -> true
    sits: {},         // situationId -> true
    scam: {},         // index -> true
    filterCat: 'all',
    query: '',
    open: {}          // itemId -> true (펼침)
  };

  function loadState() {
    try {
      var raw = localStorage.getItem(STORE_KEY);
      if (!raw) return;
      var s = JSON.parse(raw);
      if (s && typeof s === 'object') {
        state.checked = s.checked || {};
        state.sits = s.sits || {};
        state.scam = s.scam || {};
      }
    } catch (e) { /* 저장소를 못 쓰면 메모리 상태로만 동작 */ }
  }
  function saveState() {
    try {
      localStorage.setItem(STORE_KEY, JSON.stringify({
        checked: state.checked, sits: state.sits, scam: state.scam
      }));
    } catch (e) { /* ignore */ }
  }

  /* ───────── 유틸 ───────── */
  function $(sel, root) { return (root || document).querySelector(sel); }
  function $all(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }
  function esc(s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  }
  function hostOf(url) {
    try { return new URL(url).host.replace(/^www\./, ''); } catch (e) { return url; }
  }
  function todayLocal() {
    var n = new Date();
    return new Date(n.getFullYear(), n.getMonth(), n.getDate());
  }
  function parseDate(iso) {
    var p = iso.split('-');
    return new Date(Number(p[0]), Number(p[1]) - 1, Number(p[2]));
  }
  function fmtDate(d) {
    var mm = String(d.getMonth() + 1).padStart(2, '0');
    var dd = String(d.getDate()).padStart(2, '0');
    return d.getFullYear() + '.' + mm + '.' + dd;
  }
  function dday(iso) {
    var target = parseDate(iso);
    var diff = Math.round((target - todayLocal()) / 86400000);
    return diff;
  }
  function checkedCount() {
    var n = 0;
    ITEMS.forEach(function (it) { if (state.checked[it.id]) n++; });
    return n;
  }
  function matchedSituationsFor(item) {
    var list = [];
    Object.keys(state.sits).forEach(function (sid) {
      if (state.sits[sid] && item.tags.indexOf(sid) !== -1) list.push(sid);
    });
    return list;
  }
  function toast(msg) {
    var el = $('#toast');
    if (!el) return;
    el.textContent = msg;
    el.hidden = false;
    clearTimeout(toast._t);
    toast._t = setTimeout(function () { el.hidden = true; }, 1800);
  }
  function setChecked(id, val) {
    if (val) state.checked[id] = true; else delete state.checked[id];
    saveState();
  }

  /* ───────── 탭 ───────── */
  function showTab(tab, pushHash) {
    if (!$('#tab-' + tab)) tab = 'diagnose';
    state.tab = tab;
    $all('.tab').forEach(function (sec) {
      var on = sec.getAttribute('data-tab') === tab;
      sec.hidden = !on;
      sec.classList.toggle('active', on);
    });
    $all('.tabbtn').forEach(function (b) {
      var on = b.getAttribute('data-tab') === tab;
      b.classList.toggle('active', on);
      b.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    if (pushHash) {
      try { history.replaceState(null, '', '#' + tab); } catch (e) { /* ignore */ }
    }
    window.scrollTo(0, 0);
  }

  /* ═════════ 1분 진단 ═════════ */
  function renderSitGrid() {
    var grid = $('#sitGrid');
    grid.innerHTML = D.situations.map(function (s) {
      var on = !!state.sits[s.id];
      return '<button type="button" class="sit" data-sit="' + esc(s.id) + '" aria-pressed="' + (on ? 'true' : 'false') + '">' +
        '<span class="se" aria-hidden="true">' + s.emoji + '</span>' +
        '<span class="st">' + esc(s.label) + '</span>' +
        '<span class="sk" aria-hidden="true">✓</span>' +
      '</button>';
    }).join('');
    updateDxCount();
  }
  function updateDxCount() {
    var n = Object.keys(state.sits).filter(function (k) { return state.sits[k]; }).length;
    $('#dxCount').textContent = n + '개 선택';
  }
  function renderDiagnosis() {
    var res = $('#dxResult');
    var selected = Object.keys(state.sits).filter(function (k) { return state.sits[k]; });
    if (!selected.length) {
      res.hidden = true;
      return;
    }
    var ranked = [];
    ITEMS.forEach(function (it) {
      var ms = matchedSituationsFor(it);
      if (ms.length) ranked.push({ item: it, ms: ms, score: ms.length });
    });
    ranked.sort(function (a, b) {
      if (b.score !== a.score) return b.score - a.score;
      if (a.item.limitOrder !== b.item.limitOrder) return a.item.limitOrder - b.item.limitOrder;
      return a.item.name.localeCompare(b.item.name, 'ko');
    });

    // 카테고리 분포
    var catCount = {};
    ranked.forEach(function (r) { catCount[r.item.cat] = (catCount[r.item.cat] || 0) + 1; });
    var catHtml = D.categories.filter(function (c) { return catCount[c.id]; }).map(function (c) {
      return '<span class="cat-pill">' + c.icon + ' ' + esc(c.short) + ' <b>' + catCount[c.id] + '</b></span>';
    }).join('');

    var checkedN = ranked.filter(function (r) { return state.checked[r.item.id]; }).length;
    $('#dxBanner').innerHTML =
      '<span class="rb-k">진단 결과 · ' + selected.length + '개 상황 선택</span>' +
      '<div class="rb-t">지금 먼저 조회해 볼 항목 <b>' + ranked.length + '개</b></div>' +
      '<div class="rb-s">우선순위는 선택한 상황에 얼마나 겹치는지, 소멸시효가 얼마나 짧은지로 정했습니다. 이 중 ' + checkedN + '개를 확인 완료로 표시했습니다.</div>';
    $('#dxCats').innerHTML = catHtml || '';

    $('#dxRank').innerHTML = ranked.map(function (r, i) {
      var it = r.item;
      var why = r.ms.map(function (sid) { return SIT_BY_ID[sid] ? SIT_BY_ID[sid].label : sid; }).join(' · ');
      var dueTag = '';
      if (it.due) {
        var dd = dday(it.due);
        dueTag = dd >= 0
          ? '<span class="mini-tag due">마감 D-' + dd + '</span>'
          : '<span class="mini-tag due">기간 종료</span>';
      }
      return '<article class="rank-card' + (i === 0 ? ' top1' : '') + '" data-rank-item="' + esc(it.id) + '">' +
        '<span class="rank-num">' + (i + 1) + '</span>' +
        '<div class="rank-body">' +
          '<div class="rank-cat">' + CAT_BY_ID[it.cat].icon + ' ' + esc(CAT_BY_ID[it.cat].short) + '</div>' +
          '<div class="rank-name">' + esc(it.name) + '</div>' +
          '<div class="rank-why">해당: ' + esc(why) + '</div>' +
          '<div class="rank-meta">' +
            '<span class="mini-tag lim">시효 ' + esc(it.limit) + '</span>' +
            '<span class="mini-tag">' + esc(it.agency.split('(')[0].trim()) + '</span>' +
            dueTag +
            (state.checked[it.id] ? '<span class="mini-tag lim">✓ 확인 완료</span>' : '') +
          '</div>' +
          '<a class="rank-link" href="' + esc(it.url) + '" target="_blank" rel="noopener noreferrer">' + esc(it.urlName) + ' 에서 조회 →</a>' +
        '</div>' +
      '</article>';
    }).join('');
    res.hidden = false;
  }

  /* ═════════ 전체 레이더 ═════════ */
  function itemMatches(it, q) {
    if (state.filterCat !== 'all' && it.cat !== state.filterCat) return false;
    if (!q) return true;
    var hay = [it.name, it.agency, it.summary, it.limit, it.prep, CAT_BY_ID[it.cat].name, it.urlName,
      it.tags.map(function (t) { return SIT_BY_ID[t] ? SIT_BY_ID[t].label : ''; }).join(' ')].join(' ').toLowerCase();
    return q.split(/\s+/).every(function (w) { return !w || hay.indexOf(w) !== -1; });
  }
  function renderRadarStats() {
    var done = checkedCount();
    var hot = 0;
    ITEMS.forEach(function (it) {
      if (it.due && dday(it.due) >= 0 && dday(it.due) <= 30) hot++;
    });
    $('#radarStats').innerHTML =
      '<div class="rs"><div class="rsv">' + ITEMS.length + '</div><div class="rsk">수록 공식 항목</div></div>' +
      '<div class="rs"><div class="rsv">' + done + '</div><div class="rsk">내가 확인 완료</div></div>' +
      '<div class="rs"><div class="rsv">' + hot + '</div><div class="rsk">30일 내 마감</div></div>';
  }
  function renderCatChips() {
    var counts = { all: ITEMS.length };
    ITEMS.forEach(function (it) { counts[it.cat] = (counts[it.cat] || 0) + 1; });
    var chips = [{ id: 'all', label: '전체', icon: '◎' }].concat(D.categories.map(function (c) {
      return { id: c.id, label: c.short, icon: c.icon };
    }));
    $('#catChips').innerHTML = chips.map(function (c) {
      var on = state.filterCat === c.id;
      return '<button type="button" class="cat-chip" data-cat="' + esc(c.id) + '" aria-pressed="' + (on ? 'true' : 'false') + '">' +
        c.icon + ' ' + esc(c.label) + '<span class="cc">' + (counts[c.id] || 0) + '</span></button>';
    }).join('');
  }
  function itemCardHtml(it) {
    var cat = CAT_BY_ID[it.cat];
    var done = !!state.checked[it.id];
    var open = !!state.open[it.id];
    var dueTag = '';
    if (it.due) {
      var dd = dday(it.due);
      dueTag = dd >= 0
        ? '<span class="mini-tag due">마감 D-' + dd + '</span>'
        : '<span class="mini-tag due">접수 기간 종료</span>';
    }
    var steps = it.steps.map(function (s) { return '<li>' + esc(s) + '</li>'; }).join('');
    var alt = it.alt ? '<a class="btn-link alt" href="' + esc(it.alt.url) + '" target="_blank" rel="noopener noreferrer">' + esc(it.alt.label) + ' <span class="dom">↗</span></a>' : '';
    return '<article class="item' + (open ? ' open' : '') + (done ? ' done' : '') + '" data-item="' + esc(it.id) + '">' +
      '<button type="button" class="item-head" data-toggle="' + esc(it.id) + '" aria-expanded="' + (open ? 'true' : 'false') + '">' +
        '<span class="item-ico" aria-hidden="true">' + cat.icon + '</span>' +
        '<span class="item-main">' +
          '<span class="item-cat">' + esc(cat.name) + '</span>' +
          '<span class="item-name">' + esc(it.name) + '</span>' +
          '<span class="item-agency">' + esc(it.agency) + '</span>' +
          '<span class="item-tags">' +
            '<span class="mini-tag lim">시효 ' + esc(it.limit) + '</span>' +
            '<span class="mini-tag">' + esc(it.fee) + '</span>' +
            dueTag +
            (done ? '<span class="mini-tag lim">✓ 확인 완료</span>' : '') +
          '</span>' +
        '</span>' +
        '<span class="item-arrow" aria-hidden="true">▾</span>' +
      '</button>' +
      '<div class="item-body"' + (open ? '' : ' hidden') + '>' +
        '<p class="item-summary">' + esc(it.summary) + '</p>' +
        '<h4>조회·신청 단계</h4>' +
        '<ol class="item-steps">' + steps + '</ol>' +
        '<h4>남은 기한 · 소멸시효</h4>' +
        '<p class="item-limit">' + esc(it.limitDesc) + '</p>' +
        '<h4>준비물</h4>' +
        '<p class="item-prep">' + esc(it.prep) + '</p>' +
        '<h4>주의할 점</h4>' +
        '<p class="item-caution">' + esc(it.caution) + '</p>' +
        '<div class="item-actions">' +
          '<a class="btn-link" href="' + esc(it.url) + '" target="_blank" rel="noopener noreferrer">공식 사이트 열기 · ' + esc(it.urlName) + ' <span class="dom">↗</span></a>' +
          alt +
          '<button type="button" class="btn-check" data-check="' + esc(it.id) + '" aria-pressed="' + (done ? 'true' : 'false') + '">' + (done ? '✓ 확인 완료' : '확인 완료로 표시') + '</button>' +
        '</div>' +
      '</div>' +
    '</article>';
  }
  function renderRadarList() {
    var q = state.query.trim().toLowerCase();
    var list = ITEMS.filter(function (it) { return itemMatches(it, q); });
    list.sort(function (a, b) {
      if (a.limitOrder !== b.limitOrder) return a.limitOrder - b.limitOrder;
      return 0;
    });
    var html = list.map(itemCardHtml).join('');
    $('#radarList').innerHTML = html;
    $('#radarEmpty').hidden = list.length > 0;
  }
  function renderRadar() {
    renderRadarStats();
    renderCatChips();
    renderRadarList();
  }

  /* ═════════ 소멸시효·캘린더 ═════════ */
  function renderDueCards() {
    var dueItems = ITEMS.filter(function (it) { return !!it.due; });
    dueItems.sort(function (a, b) { return dday(a.due) - dday(b.due); });
    var html = dueItems.map(function (it) {
      var dd = dday(it.due);
      var over = dd < 0;
      var d1 = over ? '종료' : 'D-' + dd;
      var d2 = over ? '접수 마감' : fmtDate(parseDate(it.due)).slice(5) + ' 마감';
      var note = over
        ? '이 기간은 마감됐습니다. 다음 회차 일정은 공식 사이트 공지사항에서 확인하세요.'
        : it.limitDesc;
      return '<div class="due-card' + (over ? ' over' : '') + '" data-due="' + esc(it.id) + '">' +
        '<div class="due-dday"><div class="d1">' + d1 + '</div><div class="d2">' + d2 + '</div></div>' +
        '<div class="due-body">' +
          '<div class="due-name">' + esc(it.name) + '</div>' +
          '<div class="due-note">' + esc(note) + '</div>' +
        '</div>' +
        '<a class="due-go" href="' + esc(it.url) + '" target="_blank" rel="noopener noreferrer">확인 ↗</a>' +
      '</div>';
    }).join('');
    $('#dueWrap').innerHTML = html;
  }
  function renderTimer() {
    renderDueCards();
    var total = ITEMS.length;
    var done = checkedCount();
    var pct = Math.round(done / total * 100);
    $('#progressDone').textContent = done;
    $('#progressTotal').textContent = total;
    var fill = $('#progressFill');
    fill.style.width = pct + '%';
    var ring = $('#progressRing');
    ring.style.setProperty('--p', pct);
    ring.setAttribute('data-p', pct + '%');

    var urgent = ITEMS.filter(function (it) { return it.limitOrder <= 12; });
    var urgentDone = urgent.filter(function (it) { return state.checked[it.id]; }).length;
    var hotLeft = ITEMS.filter(function (it) { return it.due && dday(it.due) >= 0 && dday(it.due) <= 30; }).length;
    $('#progressNote').textContent = '1년 이내 항목 ' + urgent.length + '개 중 ' + urgentDone + '개 확인 · 30일 내 마감 항목 ' + hotLeft + '개. 체크한 내용은 이 브라우저에만 저장됩니다.';

    var groups = [
      { key: 'soon', cls: '', title: '1년 이내 · 먼저 확인', desc: '신청기간 제한 또는 1년 내 만료', test: function (o) { return o <= 12; } },
      { key: 'mid', cls: 'mid', title: '3년 · 놓치면 사라짐', desc: '3년 안에 청구', test: function (o) { return o > 12 && o <= 36; } },
      { key: 'five', cls: 'low', title: '5년', desc: '5년 안에 청구', test: function (o) { return o > 36 && o <= 60; } },
      { key: 'long', cls: 'low', title: '상시 · 긴 기한', desc: '기한 제한이 없거나 10년', test: function (o) { return o > 60; } }
    ];
    var html = '';
    groups.forEach(function (g) {
      var arr = ITEMS.filter(function (it) { return g.test(it.limitOrder); });
      arr.sort(function (a, b) {
        if (a.limitOrder !== b.limitOrder) return a.limitOrder - b.limitOrder;
        return a.name.localeCompare(b.name, 'ko');
      });
      if (!arr.length) return;
      html += '<div class="timer-group" data-group="' + g.key + '">' +
        '<div class="timer-group-head"><span class="tg-badge ' + g.cls + '">' + esc(g.title) + '</span><span class="tg-desc">' + esc(g.desc) + ' · ' + arr.length + '개</span></div>' +
        arr.map(function (it) {
          var doneRow = !!state.checked[it.id];
          var soon = it.limitOrder <= 12;
          return '<div class="t-row' + (doneRow ? ' done' : '') + '" data-timer-item="' + esc(it.id) + '">' +
            '<button type="button" class="t-check" data-check="' + esc(it.id) + '" aria-pressed="' + (doneRow ? 'true' : 'false') + '" aria-label="' + esc(it.name) + ' 확인 완료">✓</button>' +
            '<div class="t-main">' +
              '<div class="t-name">' + esc(it.name) + '</div>' +
              '<div class="t-agency">' + esc(it.agency) + '</div>' +
              '<div class="t-desc">' + esc(it.limitDesc) + '</div>' +
            '</div>' +
            '<div class="t-side">' +
              '<span class="t-limit' + (soon ? ' soon' : '') + '">' + esc(it.limit) + '</span>' +
              '<a class="t-go" href="' + esc(it.url) + '" target="_blank" rel="noopener noreferrer">열기 ↗</a>' +
            '</div>' +
          '</div>';
        }).join('') +
      '</div>';
    });
    $('#timerList').innerHTML = html;
  }

  /* ═════════ 스미싱·사기 방지 ═════════ */
  function renderScam() {
    $('#flagList').innerHTML = D.scam.redFlags.map(function (f, i) {
      return '<li><span class="flag-no">' + (i + 1) + '</span><div><div class="flag-t">' + esc(f.t) + '</div><div class="flag-d">' + esc(f.d) + '</div></div></li>';
    }).join('');

    $('#safeList').innerHTML = D.scam.safeCheck.map(function (t, i) {
      var on = !!state.scam[i];
      return '<button type="button" class="safe-item" data-scam="' + i + '" aria-pressed="' + (on ? 'true' : 'false') + '">' +
        '<span class="sb" aria-hidden="true">✓</span><span>' + esc(t) + '</span></button>';
    }).join('');
    updateSafeScore();

    var seen = {};
    var doms = [];
    ITEMS.forEach(function (it) {
      var h = hostOf(it.url);
      if (!seen[h]) { seen[h] = true; doms.push({ host: h, agency: it.agency.split('(')[0].trim() }); }
    });
    if (!seen['etax.seoul.go.kr']) {
      doms.push({ host: 'etax.seoul.go.kr', agency: '서울시 이택스' });
    }
    doms.sort(function (a, b) { return a.host.localeCompare(b.host); });
    $('#domainTable').innerHTML = doms.map(function (d) {
      return '<div class="dom-row"><span class="dn">' + esc(d.host) + '</span><span class="dw">' + esc(d.agency) + '</span></div>';
    }).join('');

    $('#scamContacts').innerHTML = D.scam.contacts.map(function (c) {
      return '<div class="contact"><div class="cn">' + esc(c.name) + '</div><div class="cnum">' + esc(c.num) + '</div></div>';
    }).join('');

    $('#scamSteps').innerHTML = D.scam.steps.map(function (s) { return '<li>' + esc(s) + '</li>'; }).join('');
  }
  function updateSafeScore() {
    var total = D.scam.safeCheck.length;
    var done = 0;
    for (var i = 0; i < total; i++) if (state.scam[i]) done++;
    var el = $('#safeScore');
    if (done === 0) el.textContent = '점검 ' + done + ' / ' + total + ' — 하나씩 눌러 확인해 보세요';
    else if (done === total) el.textContent = '✓ ' + total + ' / ' + total + ' 안전 점검 완료. 의심스러우면 링크를 누르지 말고 공식 번호로 확인하세요.';
    else el.textContent = '점검 ' + done + ' / ' + total + ' — ' + (total - done) + '개 더 확인해 보세요';
  }

  /* ═════════ 계산·팁 ═════════ */
  function renderTips() {
    var jr = D.tips.jangryeogeum;
    $('#jrBasis').textContent = jr.basis;

    var ys = D.tips.gyungjung.years.slice().sort(function (a, b) { return b - a; });
    $('#gjYear').innerHTML = ys.map(function (y) { return '<option value="' + y + '">' + y + '년 귀속</option>'; }).join('');

    $('#tipChecklists').innerHTML = D.tips.checklists.map(function (c) {
      return '<section class="card"><div class="card-head"><span class="step-no">✓</span><div><h3>' + esc(c.h) + '</h3></div></div>' +
        '<ul class="tip-list">' + c.items.map(function (t) { return '<li>' + esc(t) + '</li>'; }).join('') + '</ul></section>';
    }).join('');

    $('#yearList').innerHTML = D.tips.yearRound.map(function (y) {
      return '<li><span class="yw">' + esc(y.when) + '</span><span class="yd">' + esc(y.what) + '</span></li>';
    }).join('');
  }
  function runJr() {
    var cfg = D.tips.jangryeogeum;
    var house = $('#jrHouse').value;
    var income = Number($('#jrIncome').value);
    var hasChild = $('#jrChild').checked;
    var propOk = $('#jrProp').checked;
    var out = $('#jrResult');
    if (!isFinite(income) || $('#jrIncome').value === '' || income < 0) {
      out.className = 'calc-result mid';
      out.innerHTML = '부부합산 연소득을 만 원 단위로 입력해 주세요. (예: 2,800만 원 → 2800)';
      out.hidden = false;
      return;
    }
    var limitMap = { single: cfg.income.single, dual: cfg.income.dual, couple: cfg.income.couple };
    var limit = limitMap[house];
    var houseLabel = { single: '단독', dual: '홑벌이', couple: '맞벌이' }[house];
    var 근로Ok = income < limit;
    var 자녀Ok = hasChild && income < cfg.childMax;
    var 재산Ok = propOk;
    var anyOk = 재산Ok && (근로Ok || 자녀Ok);

    var html = '';
    html += '<div class="cr-head">' + (anyOk ? '신청해 볼 수 있는 요건입니다' : '요건을 다시 확인해 보세요') + '</div>';
    html += '<div class="cr-row"><span>근로장려금 소득요건 (' + houseLabel + ' ' + limit.toLocaleString() + '만 원 미만)</span><b>' + (근로Ok ? '충족' : '미충족') + '</b></div>';
    html += '<div class="cr-row"><span>자녀장려금 (18세 미만 자녀 + ' + cfg.childMax.toLocaleString() + '만 원 미만)</span><b>' + (hasChild ? (자녀Ok ? '충족' : '미충족') : '자녀 없음') + '</b></div>';
    html += '<div class="cr-row"><span>재산요건 (2억 4천만 원 미만)</span><b>' + (재산Ok ? '충족' : '미충족') + '</b></div>';
    html += '<div class="cr-note">' + esc(cfg.basis) + '. 지급액과 실제 지급 여부는 소득·재산 심사 결과에 따라 달라집니다. 정기신청은 5.1~6.1, 기한 후 신청(95% 지급)은 6.2~12.1이며 홈택스·ARS 1544-9944로 신청합니다.</div>';
    out.className = 'calc-result ' + (anyOk ? 'ok' : 'no');
    out.innerHTML = html;
    out.hidden = false;
  }
  function runGj() {
    var y = Number($('#gjYear').value);
    var out = $('#gjResult');
    var base = new Date(y + 1, 4, 31);          // 다음 해 5월 31일
    var deadline = new Date(y + 6, 4, 31);       // 법정신고기한 후 5년
    var today = todayLocal();
    var days = Math.ceil((deadline - today) / 86400000);
    var passed = days < 0;
    var html = '';
    html += '<div class="cr-head">' + y + '년 귀속 종합소득세 경정청구</div>';
    html += '<div class="cr-row"><span>법정 신고기한</span><b>' + fmtDate(base) + '</b></div>';
    html += '<div class="cr-row"><span>경정청구 마지막 날</span><b>' + fmtDate(deadline) + '</b></div>';
    html += '<div class="cr-row"><span>남은 기간 (오늘 ' + fmtDate(today) + ' 기준)</span><b>' + (passed ? '기한 지남' : 'D-' + days + ' (' + days + '일)') + '</b></div>';
    html += '<div class="cr-note">' + esc(D.tips.gyungjung.note) + ' 성실신고확인대상자는 법정신고기한이 6월 30일이므로 기한이 달라집니다. 후발적 사유(판결·계약 해제 등)는 그 사실을 안 날부터 3개월 이내에 청구합니다.</div>';
    out.className = 'calc-result ' + (passed ? 'no' : 'ok');
    out.innerHTML = html;
    out.hidden = false;
  }

  /* ═════════ 출처 모달 ═════════ */
  function buildSources() {
    var html = ITEMS.map(function (it, i) {
      return '<li><span class="sn">' + (i + 1) + '. ' + esc(it.name) + '</span><span class="su">' + esc(hostOf(it.url)) + '</span></li>';
    }).join('');
    $('#sourceList').innerHTML = html;
  }
  function openModal() {
    $('#sourceModal').hidden = false;
    document.body.style.overflow = 'hidden';
  }
  function closeModal() {
    $('#sourceModal').hidden = true;
    document.body.style.overflow = '';
  }

  /* ═════════ 이벤트 바인딩 ═════════ */
  function bind() {
    // 탭바
    $all('.tabbtn').forEach(function (b) {
      b.addEventListener('click', function () { showTab(b.getAttribute('data-tab'), true); });
    });

    // 진단 상황 토글 (위임)
    $('#sitGrid').addEventListener('click', function (e) {
      var btn = e.target.closest('.sit');
      if (!btn) return;
      var id = btn.getAttribute('data-sit');
      if (state.sits[id]) delete state.sits[id]; else state.sits[id] = true;
      btn.setAttribute('aria-pressed', state.sits[id] ? 'true' : 'false');
      saveState();
      updateDxCount();
      renderDiagnosis();
    });
    $('#dxReset').addEventListener('click', function () {
      state.sits = {};
      saveState();
      renderSitGrid();
      renderDiagnosis();
    });

    // 레이더 : 검색·분야 칩·펼침·체크
    $('#radarSearch').addEventListener('input', function (e) {
      state.query = e.target.value || '';
      renderRadarList();
    });
    $('#catChips').addEventListener('click', function (e) {
      var c = e.target.closest('.cat-chip');
      if (!c) return;
      state.filterCat = c.getAttribute('data-cat');
      renderCatChips();
      renderRadarList();
    });
    $('#radarList').addEventListener('click', function (e) {
      var t = e.target.closest('[data-toggle]');
      if (t) {
        var id = t.getAttribute('data-toggle');
        var card = t.closest('.item');
        var body = card.querySelector('.item-body');
        var willOpen = !state.open[id];
        if (willOpen) state.open[id] = true; else delete state.open[id];
        card.classList.toggle('open', willOpen);
        t.setAttribute('aria-expanded', willOpen ? 'true' : 'false');
        body.hidden = !willOpen;
        return;
      }
      var c = e.target.closest('[data-check]');
      if (c) {
        var cid = c.getAttribute('data-check');
        var val = !state.checked[cid];
        setChecked(cid, val);
        refreshAll(cid);
      }
    });

    // 소멸시효 : 체크
    $('#timerList').addEventListener('click', function (e) {
      var c = e.target.closest('[data-check]');
      if (!c) return;
      var id = c.getAttribute('data-check');
      setChecked(id, !state.checked[id]);
      refreshAll(id);
    });

    // 사기 방지 : 안전 체크
    $('#safeList').addEventListener('click', function (e) {
      var b = e.target.closest('[data-scam]');
      if (!b) return;
      var idx = b.getAttribute('data-scam');
      if (state.scam[idx]) delete state.scam[idx]; else state.scam[idx] = true;
      b.setAttribute('aria-pressed', state.scam[idx] ? 'true' : 'false');
      saveState();
      updateSafeScore();
    });

    // 계산
    $('#jrRun').addEventListener('click', runJr);
    $('#jrIncome').addEventListener('keydown', function (e) { if (e.key === 'Enter') runJr(); });
    $('#gjRun').addEventListener('click', runGj);

    // 모달
    $('#openSources').addEventListener('click', openModal);
    $('#openSources2').addEventListener('click', openModal);
    $('#closeSources').addEventListener('click', closeModal);
    $all('[data-close-modal]').forEach(function (el) { el.addEventListener('click', closeModal); });
    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && !$('#sourceModal').hidden) closeModal();
    });
  }

  /* 체크 상태 변경 시 화면 전체를 다시 그린다 (열림 상태 유지) */
  function refreshAll(changedId) {
    // 펼쳐진 카드 유지
    var openIds = {};
    Object.keys(state.open).forEach(function (k) { openIds[k] = true; });
    renderRadarList();
    renderTimer();
    renderRadarStats();
    if (Object.keys(state.sits).filter(function (k) { return state.sits[k]; }).length) renderDiagnosis();
    // 체크 직후 열려 있던 카드의 body 를 다시 열어 둔다
    Object.keys(openIds).forEach(function (id) {
      var card = $('.item[data-item="' + id + '"]');
      if (card) {
        card.classList.add('open');
        card.querySelector('.item-body').hidden = false;
        card.querySelector('.item-head').setAttribute('aria-expanded', 'true');
      }
    });
    if (changedId) {
      var sync = $('.item[data-item="' + changedId + '"] [data-check]');
      if (sync) sync.setAttribute('aria-pressed', state.checked[changedId] ? 'true' : 'false');
    }
  }

  /* ═════════ 시작 ═════════ */
  function init() {
    loadState();
    renderSitGrid();
    renderRadar();
    renderTimer();
    renderScam();
    renderTips();
    buildSources();
    renderDiagnosis();
    bind();

    var hash = (location.hash || '').replace('#', '');
    var qs = '';
    try { qs = new URLSearchParams(location.search).get('tab') || ''; } catch (e) { qs = ''; }
    if (hash && $('#tab-' + hash)) showTab(hash, false);
    else if (qs && $('#tab-' + qs)) showTab(qs, false);
    else showTab('diagnose', false);

    if ('serviceWorker' in navigator) {
      window.addEventListener('load', function () {
        navigator.serviceWorker.register('./sw.js').catch(function () {});
      });
    }
  }

  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
