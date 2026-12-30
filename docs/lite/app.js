/* =====================================================================
   한국관광 방방곡곡 라이트 — 앱 스크립트
   - 데이터: window.KT_LITE (spots-lite.js, 한국관광공사 TourAPI KorService2)
   - 지도 경계: window.KOREA_MAP (korea-map.js)
   - 저장: localStorage 'v_lite_<contentId>' (기존 풀버전 'v_<번호>'·'kt_nick'과 분리)
   ===================================================================== */
(function () {
  'use strict';
  const D = window.KT_LITE, M = window.KOREA_MAP;
  const META = D.meta || {};
  const N = D.spots.length;
  const SIDO = D.sido, GU = D.gu;
  const SHORT = ['서울', '부산', '대구', '인천', '광주', '대전', '울산', '세종', '경기', '강원', '충북', '충남', '전북', '전남', '경북', '경남', '제주'];
  const PROV_ALIAS = { '강원특별자치도': '강원도', '전북특별자치도': '전라북도' };
  // 전국 지도 집계 배지(라벨)가 놓일 쪽: -1 왼쪽, +1 오른쪽
  const LABEL_SIDE = [-1, 1, 1, -1, -1, -1, 1, -1, 1, 1, 1, -1, -1, -1, 1, 1, -1];

  const NAMES = new Array(N), SP_GU = new Array(N), SP_SIDO = new Array(N);
  const LAT = new Float64Array(N), LON = new Float64Array(N);
  const CID = new Array(N), ADDR = new Array(N), ADDR2 = new Array(N), IMG = new Array(N), CPY = new Array(N), TEL = new Array(N);
  const CT = new Array(N), T100 = new Array(N), UNIT = new Array(N), HP = new Array(N), OV = new Array(N), INFO = new Array(N);
  const WX = new Float64Array(N), WY = new Float64Array(N);
  const KX = Math.cos(36.4 * Math.PI / 180);
  const SIDO_TOT = new Array(17).fill(0);
  const SIDO_LIST = [];
  for (let k = 0; k < 17; k++) SIDO_LIST.push([]);
  const IDX_BY_CID = {};
  for (let i = 0; i < N; i++) {
    const s = D.spots[i];
    NAMES[i] = s.t; SP_GU[i] = s.g; LAT[i] = s.lat; LON[i] = s.lon;
    CID[i] = s.c; ADDR[i] = s.ia || ''; ADDR2[i] = s.ib || ''; IMG[i] = s.img || ''; CPY[i] = s.cpy || ''; TEL[i] = s.tel || '';
    CT[i] = s.ct || ''; T100[i] = s.k === 'tour100'; UNIT[i] = s.u || null; HP[i] = s.hp || ''; OV[i] = s.ov || ''; INFO[i] = s.info || {};
    SP_SIDO[i] = GU[s.g][1];
    WX[i] = s.lon * KX; WY[i] = -s.lat;
    SIDO_TOT[SP_SIDO[i]]++; SIDO_LIST[SP_SIDO[i]].push(i);
    IDX_BY_CID[s.c] = i;
  }
  // 100선 선정 단위별 명소(데이터 순서 = 공식 명단 순서)
  const UNITS = [], UNIT_BY_NAME = {};
  let T100_TOT = 0;
  for (let i = 0; i < N; i++) {
    if (!T100[i]) continue;
    T100_TOT++;
    const u = UNIT[i] || '한국관광 100선';
    if (!UNIT_BY_NAME[u]) { UNIT_BY_NAME[u] = { name: u, idx: [] }; UNITS.push(UNIT_BY_NAME[u]); }
    UNIT_BY_NAME[u].idx.push(i);
  }

  const $ = function (id) { return document.getElementById(id); };
  const fmt = function (n) { return Math.round(n).toLocaleString('ko-KR'); };
  const esc = function (s) { return String(s).replace(/[&<>"']/g, function (c) { return ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]; }); };
  const pct1 = function (v) { return (v * 100).toFixed(1); };
  const clamp = function (v, a, b) { return v < a ? a : v > b ? b : v; };
  const nowMs = function () { return (typeof performance !== 'undefined' ? performance.now() : Date.now()); };
  function whereFull(i) { const g = GU[SP_GU[i]][0]; return SIDO[SP_SIDO[i]] + (g === SIDO[SP_SIDO[i]] ? '' : ' ' + g); }
  function whereShort(i) { const g = GU[SP_GU[i]][0]; return SHORT[SP_SIDO[i]] + (g === SIDO[SP_SIDO[i]] ? (SP_SIDO[i] === 7 ? '' : '') : ' ' + g); }
  function applyStaticLabels() {
    const sub = $('natSub');
    if (sub) sub.textContent = '한국관광 100선 · 지역 대표 명소 ' + fmt(N) + '곳';
    const tot = $('natTot'); if (tot) tot.textContent = '/' + fmt(N);
  }

  /* ---------- 저장: 관광지별 개별 키 v_lite_<contentId> (풀버전과 완전히 분리) ---------- */
  const VKEY = 'v_lite_';
  const visited = new Set();
  try {
    for (let i = 0; i < N; i++) { if (localStorage.getItem(VKEY + CID[i]) === '1') visited.add(i); }
  } catch (e) { /* 저장소를 쓸 수 없으면 빈 상태로 */ }
  const sideVis = new Int16Array(17);
  function recountSido() {
    sideVis.fill(0);
    for (const i of visited) sideVis[SP_SIDO[i]]++;
  }
  recountSido();

  /* ---------- 상단 필터 ---------- */
  const CHIPS = [
    ['all', '전체'],
    ['tour100', '🏆 한국관광 100선'],
    ['region', '🌿 지역 대표 명소'],
    ['unvisited', '미방문'],
    ['visited', '방문 완료']
  ];
  let F = 'all';
  function passF(i, f) {
    f = f || F;
    if (f === 'tour100') return T100[i];
    if (f === 'region') return !T100[i];
    if (f === 'unvisited') return !visited.has(i);
    if (f === 'visited') return visited.has(i);
    return true;
  }
  const SHOWN_TOT = new Array(17).fill(0);
  const SHOWN_VIS = new Array(17).fill(0);
  function recountShown() {
    SHOWN_TOT.fill(0); SHOWN_VIS.fill(0);
    for (let i = 0; i < N; i++) {
      if (!passF(i)) continue;
      const k = SP_SIDO[i]; SHOWN_TOT[k]++;
      if (visited.has(i)) SHOWN_VIS[k]++;
    }
  }
  recountShown();
  function chipCounts(list) {
    const c = { all: 0, tour100: 0, region: 0, unvisited: 0, visited: 0 };
    for (let j = 0; j < list.length; j++) {
      const i = list[j];
      c.all++;
      if (T100[i]) c.tour100++; else c.region++;
      if (visited.has(i)) c.visited++; else c.unvisited++;
    }
    return c;
  }
  const ALL_LIST = []; for (let i = 0; i < N; i++) ALL_LIST.push(i);
  function chipsHTML(c) {
    let h = '';
    for (let k = 0; k < CHIPS.length; k++) {
      const f = CHIPS[k][0], on = F === f;
      h += '<button class="chip" type="button" data-f="' + f + '" aria-pressed="' + on + '">' + CHIPS[k][1] + ' <span class="cn">' + fmt(c[f]) + '</span></button>';
    }
    return h;
  }

  /* 방문율 색 단계 — 밝은 낮(파스텔 민트→하늘)과 포근한 밤(밤하늘 블루) 팔레트 */
  const TINT_STEPS = [['#E3F6EE', 0.05], ['#C9EEF6', 0.12], ['#A6DDFF', 0.25], ['#7DC8FF', 0.50], ['#54AEFB', 0.80]];
  const TINT_STEPS_DARK = [['#27405F', 0.05], ['#2C4C78', 0.12], ['#34669C', 0.25], ['#3F7EBD', 0.50], ['#4B90D8', 0.80]];
  function tintFor(k) {
    const tot = SHOWN_TOT[k], v = SHOWN_VIS[k];
    if (!v || !tot) return null;
    const r = v / tot;
    const steps = C.dark ? TINT_STEPS_DARK : TINT_STEPS;
    let c = steps[0][0];
    for (let j = 0; j < steps.length; j++) if (r >= steps[j][1]) c = steps[j][0];
    return c;
  }

  /* ---------- 지도 경계 (월드 좌표: x = 경도·cos, y = -위도) ---------- */
  const PROVS = [];
  const PROV_BY_SIDO = new Array(17).fill(null);
  const FRAMES = new Array(17).fill(null);
  const NAT = { minx: Infinity, maxx: -Infinity, miny: Infinity, maxy: -Infinity };

  function bboxPts(a) {
    let minx = Infinity, maxx = -Infinity, miny = Infinity, maxy = -Infinity;
    for (let j = 0; j < a.length; j++) {
      const x = a[j][0], y = a[j][1];
      if (x < minx) minx = x; if (x > maxx) maxx = x;
      if (y < miny) miny = y; if (y > maxy) maxy = y;
    }
    return { minx: minx, maxx: maxx, miny: miny, maxy: maxy };
  }
  function boxGap(a, b) {
    const dx = Math.max(b.minx - a.maxx, a.minx - b.maxx, 0);
    const dy = Math.max(b.miny - a.maxy, a.miny - b.maxy, 0);
    return Math.sqrt(dx * dx + dy * dy);
  }
  function ptGap(x, y, b) {
    const dx = Math.max(b.minx - x, x - b.maxx, 0);
    const dy = Math.max(b.miny - y, y - b.maxy, 0);
    return Math.sqrt(dx * dx + dy * dy);
  }

  (function buildProvs() {
    for (let k = 0; k < M.provs.length; k++) {
      const p = M.provs[k];
      const rings = [];
      for (let r = 0; r < p.r.length; r++) {
        const f = p.r[r], a = [];
        for (let j = 0; j < f.length; j += 2) a.push([f[j] * KX, -f[j + 1]]);
        rings.push(a);
      }
      let mainIdx = 0;
      for (let r = 1; r < rings.length; r++) if (rings[r].length > rings[mainIdx].length) mainIdx = r;
      const ringBoxes = rings.map(bboxPts);
      const path = new Path2D();
      for (let r = 0; r < rings.length; r++) {
        const a = rings[r];
        for (let j = 0; j < a.length; j++) { if (j === 0) path.moveTo(a[j][0], a[j][1]); else path.lineTo(a[j][0], a[j][1]); }
        path.closePath();
      }
      let sidoIdx = -1;
      for (let s = 0; s < SIDO.length; s++) { const want = PROV_ALIAS[SIDO[s]] || SIDO[s]; if (want === p.n) { sidoIdx = s; break; } }

      // 단독 화면 확대 범위: 본토(가장 큰 링) + 가까운 섬 + 가까운 관광지 (멀리 떨어진 섬·독도는 제외)
      const mb = ringBoxes[mainIdx];
      const box = { minx: mb.minx, maxx: mb.maxx, miny: mb.miny, maxy: mb.maxy };
      const md = Math.max(box.maxx - box.minx, box.maxy - box.miny);
      for (let pass = 0; pass < 6; pass++) {
        let grew = false;
        for (let r = 0; r < rings.length; r++) {
          if (r === mainIdx) continue;
          if (boxGap(ringBoxes[r], box) <= 0.12 * md) {
            const rb = ringBoxes[r];
            if (rb.minx < box.minx) box.minx = rb.minx;
            if (rb.maxx > box.maxx) box.maxx = rb.maxx;
            if (rb.miny < box.miny) box.miny = rb.miny;
            if (rb.maxy > box.maxy) box.maxy = rb.maxy;
            grew = true;
          }
        }
        if (!grew) break;
      }
      if (sidoIdx >= 0) {
        const md2 = Math.max(box.maxx - box.minx, box.maxy - box.miny);
        for (let j = 0; j < SIDO_LIST[sidoIdx].length; j++) {
          const i = SIDO_LIST[sidoIdx][j];
          if (ptGap(WX[i], WY[i], box) <= 0.30 * md2) {
            if (WX[i] < box.minx) box.minx = WX[i];
            if (WX[i] > box.maxx) box.maxx = WX[i];
            if (WY[i] < box.miny) box.miny = WY[i];
            if (WY[i] > box.maxy) box.maxy = WY[i];
          }
        }
      }
      // 전체 외곽(히트 테스트용)
      const full = { minx: Infinity, maxx: -Infinity, miny: Infinity, maxy: -Infinity };
      for (let r = 0; r < ringBoxes.length; r++) {
        const rb = ringBoxes[r];
        if (rb.minx < full.minx) full.minx = rb.minx; if (rb.maxx > full.maxx) full.maxx = rb.maxx;
        if (rb.miny < full.miny) full.miny = rb.miny; if (rb.maxy > full.maxy) full.maxy = rb.maxy;
      }
      // 라벨 기준점: 본토 링의 면적 중심
      const mr = rings[mainIdx];
      let A = 0, cx = 0, cy = 0;
      for (let j = 0; j < mr.length; j++) {
        const x0 = mr[j][0], y0 = mr[j][1], x1 = mr[(j + 1) % mr.length][0], y1 = mr[(j + 1) % mr.length][1];
        const cr = x0 * y1 - x1 * y0; A += cr; cx += (x0 + x1) * cr; cy += (y0 + y1) * cr;
      }
      if (Math.abs(A) < 1e-9) { cx = (mb.minx + mb.maxx) / 2; cy = (mb.miny + mb.maxy) / 2; }
      else { A /= 2; cx /= (6 * A); cy /= (6 * A); }
      const prov = { name: p.n, sido: sidoIdx, rings: rings, ringBoxes: ringBoxes, path: path, mainBox: mb, full: full, frame: box, centX: cx, centY: cy };
      PROVS.push(prov);
      if (sidoIdx >= 0) { PROV_BY_SIDO[sidoIdx] = prov; FRAMES[sidoIdx] = box; }
    }
    for (let k = 0; k < 17; k++) {
      const f = FRAMES[k]; if (!f) continue;
      if (f.minx < NAT.minx) NAT.minx = f.minx; if (f.maxx > NAT.maxx) NAT.maxx = f.maxx;
      if (f.miny < NAT.miny) NAT.miny = f.miny; if (f.maxy > NAT.maxy) NAT.maxy = f.maxy;
    }
  })();
  const NAT_W = NAT.maxx - NAT.minx, NAT_H = NAT.maxy - NAT.miny;
  const NAT_CX = (NAT.minx + NAT.maxx) / 2, NAT_CY = (NAT.miny + NAT.maxy) / 2;

  /* ---------- 색 ---------- */
  const C = {};
  function readColors() {
    const cs = getComputedStyle(document.documentElement);
    const g = function (k, fb) { return cs.getPropertyValue(k).trim() || (fb || '#888888'); };
    C.dark = !!(window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches);
    C.sea1 = g('--sea1'); C.sea2 = g('--sea2'); C.coast = g('--sea-ink'); C.leader = g('--leader');
    C.land = g('--map-land', '#FFFDF5'); C.hover = g('--map-hover', '#E3F1FF');
    C.spot = g('--pin-off', '#FFAA22'); C.spotEdge = g('--pin-off-edge', '#D9800A');
    C.visit = g('--pin-on', '#2E86FF'); C.visitEdge = g('--pin-on-ring', '#FFFFFF');
    C.lblBg = g('--lbl-bg', '#FFFFFF'); C.lblLine = g('--lbl-line', '#3A4B6E');
    C.lblName = g('--lbl-name', '#2A3550'); C.lblNum = g('--lbl-num', '#1C6FE3'); C.lblShadow = g('--lbl-shadow', 'rgba(42,53,80,.22)');
    C.lblOnBg = g('--lbl-on-bg', '#3B8DF6'); C.lblOnLine = g('--lbl-on-line', '#2A3550');
    C.lblOnText = g('--lbl-on-text', '#FFFFFF'); C.lblOnShadow = g('--lbl-on-shadow', 'rgba(30,95,192,.42)');
    C.cloud = g('--cloud', 'rgba(255,255,255,.65)'); C.wave = g('--wave', 'rgba(255,255,255,.5)');
    C.flash = C.dark ? '#5AA5FF' : '#3B8DF6';
    C.amberDeep = C.dark ? '#FFA733' : '#FF9A1F';
    C.halo = C.dark ? 'rgba(150,180,240,.16)' : 'rgba(255,255,255,.72)';
  }

  function pointInRing(a, x, y) {
    let inside = false;
    for (let i = 0, j = a.length - 1; i < a.length; j = i++) {
      const xi = a[i][0], yi = a[i][1], xj = a[j][0], yj = a[j][1];
      if (((yi > y) !== (yj > y)) && (x < (xj - xi) * (y - yi) / (yj - yi) + xi)) inside = !inside;
    }
    return inside;
  }

  function roundRectPath(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
  }

  /* ---------- 애니 지도 장식: 몽글몽글 구름·물결·반짝이 (땅과 라벨 뒤에만) ---------- */
  function drawSkyDecor(ctx, W, H) {
    const m = Math.min(W, H);
    const clouds = [
      [0.07, 0.15, 0.32], [0.93, 0.30, 0.22], [0.05, 0.60, 0.22],
      [0.16, 0.95, 0.28], [0.86, 0.94, 0.32], [0.53, 0.035, 0.16]
    ];
    ctx.save();
    ctx.fillStyle = C.cloud;
    for (let i = 0; i < clouds.length; i++) {
      const cx = clouds[i][0] * W, cy = clouds[i][1] * H, w = clouds[i][2] * m, h = w * 0.30;
      ctx.beginPath();
      ctx.arc(cx - w * 0.24, cy, h * 0.62, 0, 6.2832);
      ctx.arc(cx - w * 0.05, cy - h * 0.32, h * 0.86, 0, 6.2832);
      ctx.arc(cx + w * 0.18, cy - h * 0.10, h * 0.66, 0, 6.2832);
      ctx.arc(cx + w * 0.33, cy + h * 0.12, h * 0.44, 0, 6.2832);
      ctx.fill();
      roundRectPath(ctx, cx - w * 0.36, cy + h * 0.10, w * 0.74, h * 0.46, h * 0.23);
      ctx.fill();
    }
    ctx.strokeStyle = C.wave; ctx.lineWidth = Math.max(1.6, m * 0.007); ctx.lineCap = 'round';
    const waves = [
      [0.03, 0.86, 0.26, 0.87], [0.64, 0.86, 0.91, 0.83], [0.02, 0.47, 0.13, 0.50], [0.88, 0.50, 0.98, 0.47]
    ];
    for (let i = 0; i < waves.length; i++) {
      const wv = waves[i], x0 = wv[0] * W, x1 = wv[2] * W, y0 = wv[1] * H, y1 = wv[3] * H;
      const len = Math.max(8, Math.hypot(x1 - x0, y1 - y0));
      const amp = Math.max(1.5, len * 0.045), period = Math.max(16, len / 3.2);
      const n = Math.max(10, Math.round(len / 3));
      ctx.beginPath();
      for (let k = 0; k <= n; k++) {
        const t = k / n, x = x0 + (x1 - x0) * t;
        const y = y0 + (y1 - y0) * t + Math.sin(t * len / period * Math.PI * 2) * amp;
        if (k === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
      }
      ctx.stroke();
    }
    ctx.fillStyle = C.wave;
    const stars = [[0.14, 0.06, 0.026], [0.30, 0.10, 0.016], [0.89, 0.62, 0.020], [0.10, 0.74, 0.018], [0.72, 0.95, 0.022]];
    for (let i = 0; i < stars.length; i++) {
      const sx = stars[i][0] * W, sy = stars[i][1] * H, r = stars[i][2] * m;
      ctx.beginPath();
      ctx.moveTo(sx, sy - r);
      ctx.quadraticCurveTo(sx + r * 0.18, sy - r * 0.18, sx + r, sy);
      ctx.quadraticCurveTo(sx + r * 0.18, sy + r * 0.18, sx, sy + r);
      ctx.quadraticCurveTo(sx - r * 0.18, sy + r * 0.18, sx - r, sy);
      ctx.quadraticCurveTo(sx - r * 0.18, sy - r * 0.18, sx, sy - r);
      ctx.fill();
    }
    ctx.restore();
  }

  /* =====================================================================
     전국 지도
     ===================================================================== */
  const nat = {
    cvs: $('mapCanvas'), ctx: null, W: 0, H: 0, dpr: 1,
    fit: 1, ax: 0, ay: 0,
    view: { cx: NAT_CX, cy: NAT_CY, zf: 1 },
    anim: null, flash: null, hover: -1
  };
  nat.ctx = nat.cvs.getContext('2d');

  function natResize() {
    const r = nat.cvs.getBoundingClientRect();
    if (!r.width || !r.height) return false;
    const w = Math.round(r.width), h = Math.round(r.height);
    nat.W = w; nat.H = h;
    nat.dpr = Math.min((typeof window !== 'undefined' && window.devicePixelRatio) || 1, 3);
    nat.cvs.width = Math.round(w * nat.dpr); nat.cvs.height = Math.round(h * nat.dpr);
    const pad = 10;
    nat.fit = Math.min((w - pad * 2) / NAT_W, (h - pad * 2) / NAT_H);
    nat.ax = w / 2; nat.ay = h / 2;
    natClamp();
    return true;
  }
  function natScale() { return nat.fit * nat.view.zf; }
  function natClamp() {
    const m = 0.2;
    nat.view.cx = clamp(nat.view.cx, NAT.minx - NAT_W * m, NAT.maxx + NAT_W * m);
    nat.view.cy = clamp(nat.view.cy, NAT.miny - NAT_H * m, NAT.maxy + NAT_H * m);
    nat.view.zf = clamp(nat.view.zf, 1, 12);
  }
  function natAnimateTo(t, ms) {
    nat.anim = { from: { cx: nat.view.cx, cy: nat.view.cy, zf: nat.view.zf }, to: t, t0: nowMs(), ms: ms || 300 };
    if (typeof requestAnimationFrame === 'function') requestAnimationFrame(natStep);
  }
  function natStep(now) {
    const a = nat.anim; if (!a) return;
    const p = Math.min(1, (now - a.t0) / a.ms), e = 1 - Math.pow(1 - p, 3);
    nat.view.cx = a.from.cx + (a.to.cx - a.from.cx) * e;
    nat.view.cy = a.from.cy + (a.to.cy - a.from.cy) * e;
    nat.view.zf = a.from.zf + (a.to.zf - a.from.zf) * e;
    drawNat();
    if (p < 1) requestAnimationFrame(natStep); else nat.anim = null;
  }
  function natFitReset(instant) {
    const t = { cx: NAT_CX, cy: NAT_CY, zf: 1 };
    if (instant) { nat.view.cx = t.cx; nat.view.cy = t.cy; nat.view.zf = 1; nat.anim = null; }
    else natAnimateTo(t, 300);
  }
  function natToScreen(wx, wy) {
    const s = natScale();
    return { x: nat.ax + (wx - nat.view.cx) * s, y: nat.ay + (wy - nat.view.cy) * s };
  }

  function drawNat() {
    if (!nat.W || !nat.H) return;
    const ctx = nat.ctx, W = nat.W, H = nat.H, dpr = nat.dpr;
    const s = natScale(), tx = nat.ax - nat.view.cx * s, ty = nat.ay - nat.view.cy * s;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const g = ctx.createLinearGradient(0, 0, 0, H);
    g.addColorStop(0, C.sea1); g.addColorStop(1, C.sea2);
    ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
    drawSkyDecor(ctx, W, H);

    ctx.save();
    ctx.setTransform(dpr * s, 0, 0, dpr * s, dpr * tx, dpr * ty);
    ctx.lineJoin = 'round'; ctx.lineCap = 'round';
    for (let q = 0; q < PROVS.length; q++) {
      const p = PROVS[q];
      const tint = p.sido >= 0 ? tintFor(p.sido) : null;
      const hov = p.sido >= 0 && p.sido === nat.hover;
      ctx.fillStyle = hov ? (tint || C.hover) : (tint || C.land);
      ctx.fill(p.path);
    }
    ctx.strokeStyle = C.halo; ctx.lineWidth = 3.8 / s;
    for (let q = 0; q < PROVS.length; q++) ctx.stroke(PROVS[q].path);
    ctx.strokeStyle = C.coast; ctx.lineWidth = 1.5 / s;
    for (let q = 0; q < PROVS.length; q++) ctx.stroke(PROVS[q].path);
    ctx.restore();

    // 관광지 점 (라이트 버전은 291곳이라 조금 더 크고 또렷하게)
    const zf = nat.view.zf, l2 = Math.max(0, Math.log2(zf));
    const rU = Math.min(5.6, 1.5 + l2 * 1.3);
    const rV = Math.min(8.2, 2.9 + l2 * 1.2);
    const pad = 14;
    ctx.beginPath();
    for (let i = 0; i < N; i++) {
      if (!passF(i) || visited.has(i)) continue;
      const x = WX[i] * s + tx, y = WY[i] * s + ty;
      if (x < -pad || y < -pad || x > W + pad || y > H + pad) continue;
      ctx.moveTo(x + rU, y); ctx.arc(x, y, rU, 0, 6.2832);
    }
    ctx.fillStyle = C.spot; ctx.fill();
    if (zf >= 1.15) { ctx.lineWidth = 0.95; ctx.strokeStyle = C.spotEdge; ctx.stroke(); }

    ctx.beginPath();
    for (let i = 0; i < N; i++) {
      if (!passF(i) || !visited.has(i)) continue;
      const x = WX[i] * s + tx, y = WY[i] * s + ty;
      if (x < -pad || y < -pad || x > W + pad || y > H + pad) continue;
      ctx.moveTo(x + rV + 1.4, y); ctx.arc(x, y, rV + 1.4, 0, 6.2832);
    }
    ctx.fillStyle = C.visitEdge; ctx.fill();
    ctx.beginPath();
    for (let i = 0; i < N; i++) {
      if (!passF(i) || !visited.has(i)) continue;
      const x = WX[i] * s + tx, y = WY[i] * s + ty;
      if (x < -pad || y < -pad || x > W + pad || y > H + pad) continue;
      ctx.moveTo(x + rV, y); ctx.arc(x, y, rV, 0, 6.2832);
    }
    ctx.fillStyle = C.visit; ctx.fill();

    if (nat.hover >= 0 && PROV_BY_SIDO[nat.hover]) {
      const hp = PROV_BY_SIDO[nat.hover];
      ctx.save();
      ctx.setTransform(dpr * s, 0, 0, dpr * s, dpr * tx, dpr * ty);
      ctx.lineJoin = 'round';
      ctx.fillStyle = 'rgba(49,130,246,.10)'; ctx.fill(hp.path);
      ctx.strokeStyle = C.flash; ctx.lineWidth = 2.6 / s; ctx.stroke(hp.path);
      ctx.restore();
    }

    if (nat.flash) {
      const t = nowMs();
      if (t > nat.flash.until) nat.flash = null;
      else {
        const prov = PROV_BY_SIDO[nat.flash.k];
        const left = clamp((nat.flash.until - t) / nat.flash.dur, 0, 1);
        const puls = 0.55 + 0.45 * Math.sin(t / 150);
        if (prov) {
          ctx.save();
          ctx.setTransform(dpr * s, 0, 0, dpr * s, dpr * tx, dpr * ty);
          ctx.lineJoin = 'round';
          ctx.strokeStyle = C.flash;
          ctx.globalAlpha = 0.30 * puls * Math.min(1, left * 3); ctx.lineWidth = 9 / s; ctx.stroke(prov.path);
          ctx.globalAlpha = Math.min(1, 0.35 + left * 0.65); ctx.lineWidth = 2.8 / s; ctx.stroke(prov.path);
          ctx.restore();
        }
        if (typeof requestAnimationFrame === 'function') requestAnimationFrame(function () { drawNat(); });
      }
    }

    if (zf <= 2.1) drawNatLabels(ctx, s, tx, ty, W, H);
  }

  function drawNatLabels(ctx, s, tx, ty, W, H) {
    const fName = "400 13.5px Jua, Pretendard, -apple-system, 'Apple SD Gothic Neo', sans-serif";
    const fNum = "800 12px Pretendard, -apple-system, 'Apple SD Gothic Neo', sans-serif";
    const items = [];
    for (let k = 0; k < 17; k++) {
      const p = PROV_BY_SIDO[k]; if (!p) continue;
      const tot = SHOWN_TOT[k]; if (!tot) continue;
      const ax = p.centX * s + tx, ay = p.centY * s + ty;
      if (ax < -30 || ax > W + 30 || ay < -30 || ay > H + 30) continue;
      const v = SHOWN_VIS[k];
      const num = v + '/' + tot;
      ctx.font = fName; const nw = ctx.measureText(SHORT[k]).width;
      ctx.font = fNum; const tw = ctx.measureText(num).width;
      const w = Math.ceil(nw + 5 + tw) + 20, h = 25;
      const side = LABEL_SIDE[k];
      let x = side < 0 ? ax - 11 - w : ax + 11;
      let y = ay - h / 2;
      x = clamp(x, 3, Math.max(3, W - 3 - w));
      y = clamp(y, 3, Math.max(3, H - 3 - h));
      items.push({ k: k, ax: ax, ay: ay, num: num, nw: nw, w: w, h: h, x: x, y: y, side: side, on: v > 0 });
    }
    const obs = { x: W - 54, y: 6, w: 48, h: 152 };
    for (let it = 0; it < 100; it++) {
      let moved = false;
      for (let i = 0; i < items.length; i++) {
        const a = items[i];
        if (a.x < obs.x + obs.w + 2 && a.x + a.w > obs.x - 2 && a.y < obs.y + obs.h + 2 && a.y + a.h > obs.y - 2) {
          const nx = obs.x - 4 - a.w;
          if (nx >= 3) { a.x = nx; moved = true; }
        }
      }
      for (let i = 0; i < items.length; i++) {
        for (let j = i + 1; j < items.length; j++) {
          const a = items[i], b = items[j], pad = 3;
          if (a.x < b.x + b.w + pad && b.x < a.x + a.w + pad && a.y < b.y + b.h + pad && b.y < a.y + a.h + pad) {
            const need = Math.min(a.y + a.h + pad - b.y, b.y + b.h + pad - a.y);
            if (need <= 0) continue;
            let up = a, dn = b;
            if (a.y + a.h / 2 > b.y + b.h / 2) { up = b; dn = a; }
            let upY = up.y - need / 2, dnY = dn.y + need / 2;
            if (upY < 3) { const d = 3 - upY; upY = 3; dnY += d; }
            if (dnY + dn.h > H - 3) {
              const d = dnY + dn.h - (H - 3);
              dnY = H - 3 - dn.h;
              upY = Math.max(3, upY - d);
            }
            up.y = upY; dn.y = dnY; moved = true;
          }
        }
      }
      if (!moved) break;
    }
    ctx.lineCap = 'round';
    for (let i = 0; i < items.length; i++) {
      const t = items[i];
      const ex = t.side < 0 ? t.x + t.w : t.x, ey = t.y + t.h / 2;
      ctx.strokeStyle = C.leader; ctx.lineWidth = 1.1;
      ctx.beginPath(); ctx.moveTo(t.ax, t.ay); ctx.lineTo(ex, ey); ctx.stroke();
      ctx.fillStyle = t.on ? C.visit : C.leader;
      ctx.beginPath(); ctx.arc(t.ax, t.ay, 2.6, 0, 6.2832); ctx.fill();
      if (t.on) { ctx.strokeStyle = C.visitEdge; ctx.lineWidth = 1; ctx.stroke(); }
    }
    ctx.textBaseline = 'middle';
    for (let i = 0; i < items.length; i++) {
      const t = items[i];
      ctx.save();
      if (t.on) {
        ctx.shadowColor = C.lblOnShadow; ctx.shadowBlur = 0; ctx.shadowOffsetY = 3;
        roundRectPath(ctx, t.x, t.y, t.w, t.h, 12);
        ctx.fillStyle = C.lblOnBg; ctx.fill();
      } else {
        ctx.shadowColor = C.lblShadow; ctx.shadowBlur = 0; ctx.shadowOffsetY = 2.5;
        roundRectPath(ctx, t.x, t.y, t.w, t.h, 12);
        ctx.fillStyle = C.lblBg; ctx.fill();
      }
      ctx.restore();
      roundRectPath(ctx, t.x + 0.75, t.y + 0.75, t.w - 1.5, t.h - 1.5, 11.4);
      ctx.strokeStyle = t.on ? C.lblOnLine : C.lblLine;
      ctx.lineWidth = 1.5; ctx.stroke();
      ctx.font = fName; ctx.fillStyle = t.on ? C.lblOnText : C.lblName;
      ctx.fillText(SHORT[t.k], t.x + 10, t.y + t.h / 2 + 0.5);
      ctx.font = fNum; ctx.fillStyle = t.on ? C.lblOnText : C.lblNum;
      ctx.fillText(t.num, t.x + 10 + t.nw + 5, t.y + t.h / 2 + 0.5);
    }
    ctx.textBaseline = 'alphabetic';
  }

  /* ---------- 전국 지도 조작 ---------- */
  const nPtrs = new Map();
  let nGesture = null;
  function natLocal(e) { const r = nat.cvs.getBoundingClientRect(); return { x: e.clientX - r.left, y: e.clientY - r.top }; }
  function natZoomAt(x, y, factor) {
    nat.anim = null;
    const s0 = natScale();
    const zf = clamp(nat.view.zf * factor, 1, 12);
    const s1 = nat.fit * zf;
    const wxp = (x - (nat.ax - nat.view.cx * s0)) / s0;
    const wyp = (y - (nat.ay - nat.view.cy * s0)) / s0;
    nat.view.zf = zf;
    nat.view.cx = wxp - (x - nat.ax) / s1;
    nat.view.cy = wyp - (y - nat.ay) / s1;
    natClamp(); drawNat();
  }
  function natPointerDown(e) {
    if (e.pointerType === 'mouse' && e.button !== 0) return;
    try { nat.cvs.setPointerCapture(e.pointerId); } catch (err) {}
    nat.anim = null;
    const p = natLocal(e);
    nPtrs.set(e.pointerId, p);
    if (nPtrs.size === 1) {
      nGesture = { type: 'pan', x0: p.x, y0: p.y, cx0: nat.view.cx, cy0: nat.view.cy, moved: false, t0: Date.now() };
    } else if (nPtrs.size === 2) {
      const arr = []; nPtrs.forEach(function (v) { arr.push(v); });
      const a = arr[0], b = arr[1];
      nGesture = { type: 'pinch', d0: Math.hypot(a.x - b.x, a.y - b.y) || 1, mx: (a.x + b.x) / 2, my: (a.y + b.y) / 2, zf0: nat.view.zf, cx0: nat.view.cx, cy0: nat.view.cy };
    }
  }
  function natPointerMove(e) {
    if (!nPtrs.has(e.pointerId)) return;
    const p = natLocal(e);
    nPtrs.set(e.pointerId, p);
    if (!nGesture) return;
    const s = natScale();
    if (nGesture.type === 'pan' && nPtrs.size === 1) {
      const dx = p.x - nGesture.x0, dy = p.y - nGesture.y0;
      if (Math.abs(dx) + Math.abs(dy) > 6) nGesture.moved = true;
      if (nGesture.moved) {
        nat.view.cx = nGesture.cx0 - dx / s; nat.view.cy = nGesture.cy0 - dy / s;
        natClamp(); drawNat();
      }
    } else if (nGesture.type === 'pinch' && nPtrs.size >= 2) {
      const arr = []; nPtrs.forEach(function (v) { arr.push(v); });
      const a = arr[0], b = arr[1];
      const d = Math.hypot(a.x - b.x, a.y - b.y) || 1;
      const mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2;
      const zf = clamp(nGesture.zf0 * d / nGesture.d0, 1, 12);
      const s0 = nat.fit * nGesture.zf0, s1 = nat.fit * zf;
      const wxp = (nGesture.mx - (nat.ax - nGesture.cx0 * s0)) / s0;
      const wyp = (nGesture.my - (nat.ay - nGesture.cy0 * s0)) / s0;
      nat.view.zf = zf;
      nat.view.cx = wxp - (mx - nat.ax) / s1;
      nat.view.cy = wyp - (my - nat.ay) / s1;
      natClamp(); drawNat();
    }
  }
  function natPointerUp(e) {
    if (!nPtrs.has(e.pointerId)) return;
    const p = nPtrs.get(e.pointerId);
    nPtrs.delete(e.pointerId);
    if (nGesture && nGesture.type === 'pan' && nPtrs.size === 0) {
      const dt = Date.now() - nGesture.t0;
      if (!nGesture.moved && dt < 700) natTap(p.x, p.y);
      nGesture = null;
    } else if (nGesture && nGesture.type === 'pinch' && nPtrs.size < 2) {
      if (nPtrs.size === 1) {
        let q = null; nPtrs.forEach(function (v) { q = v; });
        nGesture = { type: 'pan', x0: q.x, y0: q.y, cx0: nat.view.cx, cy0: nat.view.cy, moved: true, t0: Date.now() };
      } else nGesture = null;
    }
  }
  function natProvAt(x, y) {
    const s = natScale(), tx = nat.ax - nat.view.cx * s, ty = nat.ay - nat.view.cy * s;
    const wx = (x - tx) / s, wy = (y - ty) / s;
    for (let q = 0; q < PROVS.length; q++) {
      const p = PROVS[q];
      if (p.sido < 0) continue;
      const fb = p.full;
      if (wx < fb.minx - 0.01 || wx > fb.maxx + 0.01 || wy < fb.miny - 0.01 || wy > fb.maxy + 0.01) continue;
      let inside = false;
      for (let r = 0; r < p.rings.length; r++) {
        const rb = p.ringBoxes[r];
        if (wx < rb.minx || wx > rb.maxx || wy < rb.miny || wy > rb.maxy) continue;
        if (pointInRing(p.rings[r], wx, wy)) inside = !inside;
      }
      if (inside) return p.sido;
    }
    let best = -1, bd = 16 / s;
    for (let k = 0; k < 17; k++) {
      const p = PROV_BY_SIDO[k]; if (!p) continue;
      const d = Math.hypot(wx - p.centX, wy - p.centY);
      if (d < bd) { bd = d; best = k; }
    }
    return best;
  }
  function natTap(x, y) {
    const k = natProvAt(x, y);
    if (k >= 0) openSido(k);
  }

  /* ---------- 전국 화면 렌더 ---------- */
  function renderNatHead() {
    const v = visited.size;
    $('natVis').textContent = fmt(v);
    const np = N ? v / N * 100 : 0;
    $('natPct').textContent = (np > 0 && np < 0.1 ? np.toFixed(2) : np.toFixed(1)) + '%';
    $('natBar').style.width = (N ? (v / N * 100) : 0).toFixed(2) + '%';
  }
  function renderNatChips() {
    const el = $('natChips'); if (!el) return;
    el.innerHTML = chipsHTML(chipCounts(ALL_LIST));
  }
  function renderProvGrid() {
    const el = $('sidoGrid'); if (!el) return;
    let h = '';
    for (let k = 0; k < 17; k++) {
      const tot = SHOWN_TOT[k], v = SHOWN_VIS[k], p = tot ? v / tot : 0;
      const tint = tintFor(k);
      const flash = nat.flash && nat.flash.k === k ? ' flash' : '';
      h += '<button class="provcell ' + (v > 0 ? 'has' : 'zero') + flash + '" type="button" data-sido="' + k + '"' +
        (tint ? ' style="--tint:' + tint + '"' : '') +
        ' aria-label="' + esc(SIDO[k]) + ' ' + tot + '곳 중 ' + v + '곳 방문, ' + pct1(p) + '%, 눌러서 이 지역만 크게 보기">' +
        '<span class="pc-line">' + (v > 0 ? '' : '<span class="pc-dot" aria-hidden="true"></span>') +
        '<b class="pc-name">' + SHORT[k] + '</b><span class="pc-count">' + v + '/' + tot + '</span></span>' +
        '<span class="pc-bar" aria-hidden="true"><i style="width:' + pct1(p) + '%"></i></span>' +
        '</button>';
    }
    el.innerHTML = h;
  }

  /* ---------- 관광지 카드 ---------- */
  function lcardHTML(i, compactWhere) {
    const on = visited.has(i);
    const gu = GU[SP_GU[i]][0];
    const where = compactWhere ? gu : whereShort(i);
    const badge = T100[i] ? '<span class="l-badge t100">🏆 100선</span>' : '<span class="l-badge region">🌿 지역 대표</span>';
    const sub = T100[i] ? (UNIT[i] || '한국관광 100선') : '지역 대표 명소';
    return '<div class="lcard ' + (on ? 'on' : 'off') + '" data-i="' + i + '">' +
      '<button class="lmain" type="button" data-act="detail" data-i="' + i + '" aria-label="' + esc(NAMES[i]) + ' 상세 정보 보기">' +
        '<span class="l-top">' + badge + '<span class="l-gu">' + esc(where) + '</span></span>' +
        '<span class="l-name">' + esc(NAMES[i]) + '</span>' +
        '<span class="l-sub">' + esc(sub) + '</span>' +
      '</button>' +
      '<button class="lcheck" type="button" data-act="toggle" data-i="' + i + '" aria-pressed="' + on + '" aria-label="' + esc(NAMES[i]) + (on ? ' — 가본 곳, 눌러서 해제' : ' — 가봤어요로 표시') + '"></button>' +
    '</div>';
  }
  function natListIndices() {
    const out = [];
    for (let i = 0; i < N; i++) if (passF(i)) out.push(i);
    return out;
  }
  let natLimit = 12;
  function renderSpotList() {
    const el = $('spotList'); if (!el) return;
    const list = natListIndices();
    const lim = Math.min(list.length, natLimit);
    if (!list.length) el.innerHTML = '<p class="sdempty-cell">조건에 맞는 관광지가 없어요.<br>다른 필터를 골라 보세요.</p>';
    else { let h = ''; for (let j = 0; j < lim; j++) h += lcardHTML(list[j], false); el.innerHTML = h; }
    const more = $('spotListMore'), rest = list.length - lim;
    if (rest > 0) { more.hidden = false; more.textContent = fmt(rest) + '곳 더 보기'; } else more.hidden = true;
    const title = $('spotListTitle'), sub = $('spotListSub');
    if (title) title.textContent = F === 'tour100' ? '한국관광 100선' : F === 'region' ? '지역 대표 명소' : F === 'unvisited' ? '미방문 관광지' : F === 'visited' ? '방문 완료' : '관광지 목록';
    if (sub) sub.textContent = fmt(list.length) + '곳 · 눌러서 상세 정보 보기';
  }
  function renderNatAll() {
    renderNatHead(); renderNatChips(); renderProvGrid(); renderSpotList(); drawNat();
  }

  let toastTimer = null;
  function showNatToast(k, added, removed) {
    const el = $('natToast');
    const tot = SIDO_TOT[k], v = sideVis[k], p = tot ? v / tot : 0;
    let delta;
    if (added > 0 && removed > 0) delta = '+' + added + '곳 추가 · ' + removed + '곳 해제';
    else if (added > 0) delta = '+' + added + '곳 추가';
    else if (removed > 0) delta = removed + '곳 해제';
    else delta = '변경 없음';
    el.innerHTML = '<span class="nt-check" aria-hidden="true">✓</span>' +
      '<span class="nt-body"><b>' + SHORT[k] + ' 집계 완료</b>' +
      '<span>' + v + '/' + tot + '곳 (' + pct1(p) + '%) · ' + delta + '</span></span>';
    el.hidden = false;
    el.classList.remove('show');
    void el.offsetWidth;
    el.classList.add('show');
    if (toastTimer) clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { el.classList.remove('show'); el.hidden = true; }, 5200);
  }

  /* =====================================================================
     시·도 단독 화면 (드릴다운)
     ===================================================================== */
  const sd = {
    cur: -1, q: '', sort: 'default', gu: -1, sel: -1, limit: 30,
    before: null,
    cvs: $('sdCanvas'), ctx: null, W: 0, H: 0, dpr: 1,
    fit: 1, ax: 0, ay: 0, frame: null, cx0: 0, cy0: 0,
    view: { cx: 0, cy: 0, zf: 1 }, anim: null, pulse: null
  };
  sd.ctx = sd.cvs.getContext('2d');

  function sdResize(resetView) {
    if (sd.cur < 0) return;
    const r = sd.cvs.getBoundingClientRect();
    if (!r.width || !r.height) return;
    sd.W = Math.round(r.width); sd.H = Math.round(r.height);
    sd.dpr = Math.min((typeof window !== 'undefined' && window.devicePixelRatio) || 1, 3);
    sd.cvs.width = Math.round(sd.W * sd.dpr); sd.cvs.height = Math.round(sd.H * sd.dpr);
    const f = sd.frame = FRAMES[sd.cur];
    const padT = 16, padB = 16, padL = 16, padR = 56;
    sd.fit = Math.min((sd.W - padL - padR) / (f.maxx - f.minx), (sd.H - padT - padB) / (f.maxy - f.miny));
    sd.ax = padL + (sd.W - padL - padR) / 2; sd.ay = sd.H / 2;
    sd.cx0 = (f.minx + f.maxx) / 2; sd.cy0 = (f.miny + f.maxy) / 2;
    if (resetView) { sd.view.cx = sd.cx0; sd.view.cy = sd.cy0; sd.view.zf = 1; sd.anim = null; }
    sdClamp();
  }
  function sdScale() { return sd.fit * sd.view.zf; }
  function sdClamp() {
    const f = sd.frame; if (!f) return;
    const w = f.maxx - f.minx, h = f.maxy - f.miny, m = 0.25;
    sd.view.cx = clamp(sd.view.cx, f.minx - w * m, f.maxx + w * m);
    sd.view.cy = clamp(sd.view.cy, f.miny - h * m, f.maxy + h * m);
    sd.view.zf = clamp(sd.view.zf, 1, 14);
  }
  function sdAnimateTo(t, ms) {
    sd.anim = { from: { cx: sd.view.cx, cy: sd.view.cy, zf: sd.view.zf }, to: t, t0: nowMs(), ms: ms || 300 };
    if (typeof requestAnimationFrame === 'function') requestAnimationFrame(sdStep);
  }
  function sdStep(now) {
    const a = sd.anim; if (!a) return;
    const p = Math.min(1, (now - a.t0) / a.ms), e = 1 - Math.pow(1 - p, 3);
    sd.view.cx = a.from.cx + (a.to.cx - a.from.cx) * e;
    sd.view.cy = a.from.cy + (a.to.cy - a.from.cy) * e;
    sd.view.zf = a.from.zf + (a.to.zf - a.from.zf) * e;
    drawSd();
    if (p < 1) requestAnimationFrame(sdStep); else sd.anim = null;
  }
  function sdFitReset(instant) {
    const t = { cx: sd.cx0, cy: sd.cy0, zf: 1 };
    if (instant) { sd.view.cx = t.cx; sd.view.cy = t.cy; sd.view.zf = 1; sd.anim = null; }
    else sdAnimateTo(t, 300);
  }
  function sdToScreen(wx, wy) {
    const s = sdScale();
    return { x: sd.ax + (wx - sd.view.cx) * s, y: sd.ay + (wy - sd.view.cy) * s };
  }

  function drawSd() {
    if (sd.cur < 0 || !sd.W || !sd.H) return;
    const ctx = sd.ctx, W = sd.W, H = sd.H, dpr = sd.dpr;
    const prov = PROV_BY_SIDO[sd.cur];
    const s = sdScale(), tx = sd.ax - sd.view.cx * s, ty = sd.ay - sd.view.cy * s;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    const g = ctx.createLinearGradient(0, 0, 0, H);
    g.addColorStop(0, C.sea1); g.addColorStop(1, C.sea2);
    ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
    drawSkyDecor(ctx, W, H);

    ctx.save();
    ctx.setTransform(dpr * s, 0, 0, dpr * s, dpr * tx, dpr * ty);
    ctx.lineJoin = 'round'; ctx.lineCap = 'round';
    ctx.fillStyle = tintFor(sd.cur) || C.land; ctx.fill(prov.path);
    ctx.strokeStyle = C.halo; ctx.lineWidth = 5 / s; ctx.stroke(prov.path);
    ctx.strokeStyle = C.coast; ctx.lineWidth = 2 / s; ctx.stroke(prov.path);
    ctx.restore();

    const zf = sd.view.zf, l2 = Math.max(0, Math.log2(zf));
    const rU = clamp(3.0 + l2 * 1.15, 2.8, 7.6);
    const rV = clamp(4.0 + l2 * 1.15, 3.8, 8.6);
    const list = SIDO_LIST[sd.cur];
    const pad = 16;
    ctx.beginPath();
    for (let j = 0; j < list.length; j++) {
      const i = list[j]; if (!passF(i) || visited.has(i)) continue;
      const x = WX[i] * s + tx, y = WY[i] * s + ty;
      if (x < -pad || y < -pad || x > W + pad || y > H + pad) continue;
      ctx.moveTo(x + rU, y); ctx.arc(x, y, rU, 0, 6.2832);
    }
    ctx.fillStyle = C.spot; ctx.fill();
    ctx.lineWidth = 1.2; ctx.strokeStyle = C.spotEdge; ctx.stroke();
    ctx.beginPath();
    for (let j = 0; j < list.length; j++) {
      const i = list[j]; if (!passF(i) || !visited.has(i)) continue;
      const x = WX[i] * s + tx, y = WY[i] * s + ty;
      if (x < -pad || y < -pad || x > W + pad || y > H + pad) continue;
      ctx.moveTo(x + rV + 1.4, y); ctx.arc(x, y, rV + 1.4, 0, 6.2832);
    }
    ctx.fillStyle = C.visitEdge; ctx.fill();
    ctx.beginPath();
    for (let j = 0; j < list.length; j++) {
      const i = list[j]; if (!passF(i) || !visited.has(i)) continue;
      const x = WX[i] * s + tx, y = WY[i] * s + ty;
      if (x < -pad || y < -pad || x > W + pad || y > H + pad) continue;
      ctx.moveTo(x + rV, y); ctx.arc(x, y, rV, 0, 6.2832);
    }
    ctx.fillStyle = C.visit; ctx.fill();

    if (sd.sel >= 0 && SP_SIDO[sd.sel] === sd.cur && passF(sd.sel)) {
      const i = sd.sel;
      const x = WX[i] * s + tx, y = WY[i] * s + ty;
      const rr = (visited.has(i) ? rV : rU) + 6.5;
      ctx.beginPath(); ctx.arc(x, y, rr, 0, 6.2832); ctx.lineWidth = 2.8; ctx.strokeStyle = '#FFFFFF'; ctx.stroke();
      ctx.beginPath(); ctx.arc(x, y, rr, 0, 6.2832); ctx.lineWidth = 2; ctx.strokeStyle = C.visit; ctx.stroke();
    }

    if (sd.pulse) {
      const now = nowMs();
      const p = (now - sd.pulse.t0) / 680;
      if (p >= 1) sd.pulse = null;
      else {
        const i = sd.pulse.i;
        const x = WX[i] * s + tx, y = WY[i] * s + ty;
        const rr = (visited.has(i) ? rV : rU) + 3 + p * 26;
        ctx.beginPath(); ctx.arc(x, y, rr, 0, 6.2832);
        ctx.lineWidth = 3 * (1 - p) + 0.6;
        ctx.strokeStyle = sd.pulse.on ? C.visit : C.amberDeep;
        ctx.globalAlpha = Math.max(0, 1 - p);
        ctx.stroke();
        ctx.globalAlpha = 1;
        if (typeof requestAnimationFrame === 'function') requestAnimationFrame(function () { drawSd(); });
      }
    }
  }

  function sdLocal(e) { const r = sd.cvs.getBoundingClientRect(); return { x: e.clientX - r.left, y: e.clientY - r.top }; }
  function sdZoomAt(x, y, factor) {
    sd.anim = null;
    const s0 = sdScale();
    const zf = clamp(sd.view.zf * factor, 1, 14);
    const s1 = sd.fit * zf;
    const wxp = (x - (sd.ax - sd.view.cx * s0)) / s0;
    const wyp = (y - (sd.ay - sd.view.cy * s0)) / s0;
    sd.view.zf = zf;
    sd.view.cx = wxp - (x - sd.ax) / s1;
    sd.view.cy = wyp - (y - sd.ay) / s1;
    sdClamp(); drawSd();
  }
  function sdHitTest(x, y) {
    if (sd.cur < 0) return -1;
    const s = sdScale(), tx = sd.ax - sd.view.cx * s, ty = sd.ay - sd.view.cy * s;
    const list = SIDO_LIST[sd.cur];
    let best = -1, bd = Infinity;
    const thr = 19;
    for (let j = 0; j < list.length; j++) {
      const i = list[j];
      if (!passF(i)) continue;
      const dx = WX[i] * s + tx - x, dy = WY[i] * s + ty - y;
      const d = dx * dx + dy * dy;
      if (d < bd && d <= thr * thr) { bd = d; best = i; }
    }
    return best;
  }
  function sdTap(x, y) {
    const hit = sdHitTest(x, y);
    if (hit >= 0) {
      sd.sel = hit;
      renderSidoGrid();
      drawSd();
      openDetail(hit);
    }
  }
  const sPtrs = new Map();
  let sGesture = null;
  function sdPointerDown(e) {
    if (e.pointerType === 'mouse' && e.button !== 0) return;
    try { sd.cvs.setPointerCapture(e.pointerId); } catch (err) {}
    sd.anim = null;
    const p = sdLocal(e);
    sPtrs.set(e.pointerId, p);
    if (sPtrs.size === 1) {
      sGesture = { type: 'pan', x0: p.x, y0: p.y, cx0: sd.view.cx, cy0: sd.view.cy, moved: false, t0: Date.now() };
    } else if (sPtrs.size === 2) {
      const arr = []; sPtrs.forEach(function (v) { arr.push(v); });
      const a = arr[0], b = arr[1];
      sGesture = { type: 'pinch', d0: Math.hypot(a.x - b.x, a.y - b.y) || 1, mx: (a.x + b.x) / 2, my: (a.y + b.y) / 2, zf0: sd.view.zf, cx0: sd.view.cx, cy0: sd.view.cy };
    }
  }
  function sdPointerMove(e) {
    if (!sPtrs.has(e.pointerId)) return;
    const p = sdLocal(e);
    sPtrs.set(e.pointerId, p);
    if (!sGesture) return;
    const s = sdScale();
    if (sGesture.type === 'pan' && sPtrs.size === 1) {
      const dx = p.x - sGesture.x0, dy = p.y - sGesture.y0;
      if (Math.abs(dx) + Math.abs(dy) > 6) sGesture.moved = true;
      if (sGesture.moved) {
        sd.view.cx = sGesture.cx0 - dx / s; sd.view.cy = sGesture.cy0 - dy / s;
        sdClamp(); drawSd();
      }
    } else if (sGesture.type === 'pinch' && sPtrs.size >= 2) {
      const arr = []; sPtrs.forEach(function (v) { arr.push(v); });
      const a = arr[0], b = arr[1];
      const d = Math.hypot(a.x - b.x, a.y - b.y) || 1;
      const mx = (a.x + b.x) / 2, my = (a.y + b.y) / 2;
      const zf = clamp(sGesture.zf0 * d / sGesture.d0, 1, 14);
      const s0 = sd.fit * sGesture.zf0, s1 = sd.fit * zf;
      const wxp = (sGesture.mx - (sd.ax - sGesture.cx0 * s0)) / s0;
      const wyp = (sGesture.my - (sd.ay - sGesture.cy0 * s0)) / s0;
      sd.view.zf = zf;
      sd.view.cx = wxp - (mx - sd.ax) / s1;
      sd.view.cy = wyp - (my - sd.ay) / s1;
      sdClamp(); drawSd();
    }
  }
  function sdPointerUp(e) {
    if (!sPtrs.has(e.pointerId)) return;
    const p = sPtrs.get(e.pointerId);
    sPtrs.delete(e.pointerId);
    if (sGesture && sGesture.type === 'pan' && sPtrs.size === 0) {
      const dt = Date.now() - sGesture.t0;
      if (!sGesture.moved && dt < 700) sdTap(p.x, p.y);
      sGesture = null;
    } else if (sGesture && sGesture.type === 'pinch' && sPtrs.size < 2) {
      if (sPtrs.size === 1) {
        let q = null; sPtrs.forEach(function (v) { q = v; });
        sGesture = { type: 'pan', x0: q.x, y0: q.y, cx0: sd.view.cx, cy0: sd.view.cy, moved: true, t0: Date.now() };
      } else sGesture = null;
    }
  }

  /* ---------- 드릴다운 렌더 ---------- */
  function renderSidoHead() {
    if (sd.cur < 0) return;
    const k = sd.cur, tot = SIDO_TOT[k], v = sideVis[k], p = tot ? v / tot : 0;
    $('sdName').textContent = SIDO[k];
    $('sdVis').textContent = v;
    $('sdTot').textContent = tot;
    $('sdPct').textContent = pct1(p) + '%';
    $('sdBar').style.width = (p * 100).toFixed(1) + '%';
  }
  function buildSidoGu() {
    const k = sd.cur, sel = $('sdGu');
    const counts = new Map();
    for (let j = 0; j < SIDO_LIST[k].length; j++) { if (!passF(SIDO_LIST[k][j])) continue; const g = SP_GU[SIDO_LIST[k][j]]; counts.set(g, (counts.get(g) || 0) + 1); }
    const arr = Array.from(counts.keys()).sort(function (a, b) { return counts.get(b) - counts.get(a) || GU[a][0].localeCompare(GU[b][0], 'ko'); });
    let h = '<option value="-1">시·군·구 전체</option>';
    for (let j = 0; j < arr.length; j++) h += '<option value="' + arr[j] + '">' + esc(GU[arr[j]][0]) + ' (' + counts.get(arr[j]) + ')</option>';
    sel.innerHTML = h; sel.value = '-1';
  }
  function renderSdChips() {
    if (sd.cur < 0) return;
    const el = $('sdFilterChips'); if (!el) return;
    el.innerHTML = chipsHTML(chipCounts(SIDO_LIST[sd.cur]));
  }
  function sidoMatches() {
    const k = sd.cur, q = sd.q.trim().toLowerCase(), gu = sd.gu;
    const out = [];
    for (let j = 0; j < SIDO_LIST[k].length; j++) {
      const i = SIDO_LIST[k][j];
      if (!passF(i)) continue;
      if (gu >= 0 && SP_GU[i] !== gu) continue;
      if (q && (NAMES[i] + ' ' + GU[SP_GU[i]][0] + ' ' + (UNIT[i] || '')).toLowerCase().indexOf(q) < 0) continue;
      out.push(i);
    }
    if (sd.sort === 'name') out.sort(function (a, b) { return NAMES[a].localeCompare(NAMES[b], 'ko') || a - b; });
    else if (sd.sort === 'gu') out.sort(function (a, b) { return GU[SP_GU[a]][0].localeCompare(GU[SP_GU[b]][0], 'ko') || a - b; });
    else out.sort(function (a, b) { return (T100[b] ? 1 : 0) - (T100[a] ? 1 : 0) || a - b; });
    return out;
  }
  function renderSidoGrid() {
    const el = $('sdGrid'); if (!el || sd.cur < 0) return;
    const list = sidoMatches();
    const lim = Math.min(list.length, sd.limit);
    if (!list.length) {
      el.innerHTML = '<p class="sdempty-cell">조건에 맞는 관광지가 없어요.<br>검색어나 필터를 바꿔 보세요.</p>';
    } else {
      let h = '';
      for (let j = 0; j < lim; j++) h += lcardHTML(list[j], true);
      el.innerHTML = h;
    }
    const more = $('sdMore'), rest = list.length - lim;
    if (rest > 0) { more.hidden = false; more.textContent = fmt(rest) + '곳 더 보기'; } else more.hidden = true;
    let onCnt = 0;
    for (let j = 0; j < list.length; j++) if (visited.has(list[j])) onCnt++;
    $('sdCountLine').innerHTML = '조건에 맞는 <b>' + fmt(list.length) + '곳</b> · 가본 곳 <b>' + fmt(onCnt) + '곳</b> · ' +
      (sd.sort === 'name' ? '이름순' : sd.sort === 'gu' ? '시·군·구별' : '100선 먼저');
  }
  function renderSidoAll() {
    renderSidoHead(); renderSdChips(); renderSidoGrid(); drawSd();
  }

  function openSido(k, opts) {
    opts = opts || {};
    if (k < 0 || k > 16) return;
    sd.cur = k; sd.q = ''; sd.sort = 'default'; sd.gu = -1; sd.sel = -1; sd.limit = 30;
    sd.pulse = null;
    sd.before = new Set();
    for (let j = 0; j < SIDO_LIST[k].length; j++) { const i = SIDO_LIST[k][j]; if (visited.has(i)) sd.before.add(i); }
    $('sdSearch').value = ''; $('sdSearchClear').classList.remove('show');
    $('natSearchList').hidden = true;
    document.body.classList.add('in-sido');
    $('view-sido').classList.add('open');
    $('sdBody').scrollTop = 0;
    buildSidoGu();
    if (opts.gu != null && opts.gu >= 0) sd.gu = opts.gu;
    sd.frame = FRAMES[k];
    sdResize(true);
    sdFitReset(true);
    renderSidoAll();
    if (opts.focus != null && opts.focus >= 0) focusSidoSpot(opts.focus);
  }

  function focusSidoSpot(i) {
    const k = sd.cur; if (k < 0 || SP_SIDO[i] !== k) return;
    if (!passF(i)) {
      F = 'all';
      recountShown(); renderNatChips(); renderProvGrid(); renderSpotList(); drawNat();
      renderSdChips(); buildSidoGu();
    }
    sd.q = ''; $('sdSearch').value = ''; $('sdSearchClear').classList.remove('show');
    sd.gu = -1; sd.sort = 'default';
    const pos = sidoMatches().indexOf(i);
    sd.limit = Math.max(sd.limit, pos + 10);
    sd.sel = i;
    renderSdChips(); renderSidoGrid();
    const zf = clamp(Math.max(sd.view.zf, 2.2), 1, 6);
    sdAnimateTo({ cx: WX[i], cy: WY[i], zf: zf }, 320);
    drawSd();
    if (typeof requestAnimationFrame === 'function') requestAnimationFrame(function () {
      const el = document.querySelector('#sdGrid .lcard[data-i="' + i + '"]');
      if (el) {
        el.classList.add('focus');
        if (el.scrollIntoView) el.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
      }
    });
  }

  function sdCenterOnSpot(i) {
    const zf = clamp(Math.max(sd.view.zf, 2.2), 1, 6);
    sdAnimateTo({ cx: WX[i], cy: WY[i], zf: zf }, 300);
  }

  function closeSido() {
    const k = sd.cur;
    if (k < 0) return;
    let added = 0, removed = 0;
    for (let j = 0; j < SIDO_LIST[k].length; j++) {
      const i = SIDO_LIST[k][j];
      const was = sd.before ? sd.before.has(i) : false, now = visited.has(i);
      if (now && !was) added++; else if (!now && was) removed++;
    }
    sd.sel = -1; sd.pulse = null; sd.anim = null;
    $('view-sido').classList.remove('open');
    document.body.classList.remove('in-sido');
    sd.cur = -1; sd.before = null;
    nat.flash = { k: k, until: nowMs() + 3600, dur: 3600 };
    switchTab('map');
    natFitReset(true);
    renderNatAll();
    const np = $('natPage'); if (np) np.scrollTop = 0;
    showNatToast(k, added, removed);
    if (typeof requestAnimationFrame === 'function') requestAnimationFrame(function () { drawNat(); });
  }

  /* =====================================================================
     관광지 상세 정보 바텀시트
     ===================================================================== */
  let detailIdx = -1, detailLastFocus = null;

  function telHTML(v) {
    const e = esc(v);
    return e.replace(/(\(?0\d{1,2}\)?[-.\s]\d{3,4}[-.\s]\d{4}|\b\d{3,4}[-.\s]\d{4}\b)/g, function (m) {
      const d = m.replace(/[^\d]/g, '');
      return '<a href="tel:' + d + '">' + m + '</a>';
    });
  }
  function photoFallback(name) {
    return '<div class="dphoto-fallback" role="img" aria-label="대표 사진 준비 중"><span class="pf-emoji" aria-hidden="true">🏞️</span><span>' + esc(name) + ' 대표 사진이 아직 준비되지 않았어요</span></div>';
  }
  function infoRows(i) {
    const rows = [];
    const addr = (ADDR[i] || '') + (ADDR2[i] ? ' ' + ADDR2[i] : '');
    if (addr) rows.push({ k: '주소', v: addr, copy: true, icon: '📍' });
    const inf = INFO[i] || {};
    if (inf.hours) rows.push({ k: '이용시간', v: inf.hours, icon: '🕒' });
    if (inf.off) rows.push({ k: '휴무일', v: inf.off, icon: '📅' });
    if (inf.park) rows.push({ k: '주차', v: inf.park, icon: '🅿️' });
    const tel = inf.tel || TEL[i];
    if (tel) rows.push({ k: '문의전화', v: tel, tel: true, icon: '☎️' });
    if (inf.exp) rows.push({ k: '체험안내', v: inf.exp, icon: '🎨' });
    if (inf.fee) rows.push({ k: '이용요금', v: inf.fee, icon: '🎫' });
    if (inf.spend) rows.push({ k: '소요시간', v: inf.spend, icon: '⏳' });
    if (inf.opendate) rows.push({ k: '개장일', v: inf.opendate, icon: '🗓️' });
    if (inf.baby) rows.push({ k: '유모차', v: inf.baby, icon: '👶' });
    if (inf.pet) rows.push({ k: '반려동물', v: inf.pet, icon: '🐶' });
    if (inf.sale) rows.push({ k: '판매품목', v: inf.sale, icon: '🛍️' });
    if (inf.restroom) rows.push({ k: '화장실', v: inf.restroom, icon: '🚻' });
    if (inf.dist) rows.push({ k: '코스 거리', v: inf.dist, icon: '🧭' });
    if (inf.sched) rows.push({ k: '코스 일정', v: inf.sched, icon: '🗺️' });
    if (inf.taketime) rows.push({ k: '소요 시간', v: inf.taketime, icon: '⏱️' });
    if (inf.theme) rows.push({ k: '테마', v: inf.theme, icon: '🌿' });
    if (HP[i]) rows.push({ k: '공식 홈페이지', v: HP[i], link: HP[i], icon: '🔗' });
    return rows;
  }

  function renderDetail() {
    const i = detailIdx; if (i < 0) return;
    const on = visited.has(i);
    const gu = GU[SP_GU[i]][0];
    const where = SIDO[SP_SIDO[i]] + (gu === SIDO[SP_SIDO[i]] ? '' : ' ' + gu);

    let bh = '';
    if (T100[i]) {
      bh += '<span class="sb t100">🏆 한국관광 100선</span>';
      if (UNIT[i]) bh += '<span class="sb t100u">' + esc(UNIT[i]) + '</span>';
    } else {
      bh += '<span class="sb region">🌿 지역 대표 명소</span>';
    }
    bh += '<span class="sb where">' + esc(where) + '</span>';
    $('spotBadges').innerHTML = bh;
    $('spotTitle').textContent = NAMES[i];

    // 대표 사진 (원본 비율 유지 · object-fit: contain) / 실패 시 대체 일러스트
    if (IMG[i]) {
      const typeTxt = CPY[i] === 'Type3' ? '공공누리 제3유형(출처표시·변경금지)' : (CPY[i] === 'Type1' ? '공공누리 제1유형(출처표시)' : '출처표시');
      $('spotPhoto').innerHTML = '<div class="dphoto"><img src="' + esc(IMG[i]) + '" alt="' + esc(NAMES[i]) + ' 대표 사진" loading="lazy" referrerpolicy="no-referrer">' +
        '<div class="dphoto-attr">사진: 한국관광공사 TourAPI · ' + typeTxt + '</div></div>';
      const im = $('spotPhoto').querySelector('img');
      if (im) im.addEventListener('error', function () { $('spotPhoto').innerHTML = photoFallback(NAMES[i]); });
    } else {
      $('spotPhoto').innerHTML = photoFallback(NAMES[i]);
    }

    // 소개(개요)
    const ovp = OV[i] ? OV[i].split(/\n+/).map(function (s) { return s.trim(); }).filter(Boolean) : [];
    $('spotOv').innerHTML = ovp.length
      ? '<section class="dsec"><h3>소개</h3><div class="dov">' + ovp.map(function (p) { return '<p>' + esc(p) + '</p>'; }).join('') + '</div></section>'
      : '';

    // 이용 정보
    const rows = infoRows(i);
    let ih = '';
    for (let k = 0; k < rows.length; k++) {
      const r = rows[k];
      let vhtml;
      if (r.tel) vhtml = telHTML(r.v);
      else if (r.link) vhtml = '<a href="' + esc(r.link) + '" target="_blank" rel="noopener noreferrer">' + esc(r.link) + '</a>';
      else vhtml = esc(r.v);
      ih += '<div class="dirow"><span class="diico" aria-hidden="true">' + r.icon + '</span>' +
        '<div class="dibody"><span class="dik">' + r.k + '</span><div class="div">' + vhtml + '</div></div>' +
        (r.copy ? '<button class="copybtn" type="button" data-act="copy" data-copy="' + esc(r.v) + '">복사</button>' : '') + '</div>';
    }
    const links = '<div class="dlinks">' +
      '<a class="dmaplink" href="https://www.google.com/maps/search/?api=1&amp;query=' + LAT[i] + ',' + LON[i] + '" target="_blank" rel="noopener noreferrer">🗺️ Google 지도에서 열기</a>' +
      '</div>';
    $('spotInfo').innerHTML = (rows.length ? '<section class="dsec"><h3>이용 정보</h3><div class="dinfo">' + ih + '</div>' + links + '</section>' : links);

    $('spotSrc').textContent = 'TourAPI contentId ' + CID[i] + (CT[i] ? ' · contentTypeId ' + CT[i] : '') + ' · 한국관광공사 TourAPI(KorService2) · 이용허락범위 제한 없음';

    $('spotFoot').innerHTML =
      '<button class="btn ' + (on ? 'unmark' : 'mark') + '" type="button" data-act="dtoggle" data-i="' + i + '" aria-pressed="' + on + '">' + (on ? '↩ 방문 취소' : '가봤어요 ✓') + '</button>' +
      '<button class="btn ghost mini" type="button" data-act="dmap" data-i="' + i + '">📍 지도에서 보기</button>';
  }

  function openDetail(i) {
    if (i < 0 || i >= N) return;
    detailIdx = i;
    detailLastFocus = document.activeElement;
    if (sd.cur >= 0 && SP_SIDO[i] === sd.cur) { sd.sel = i; drawSd(); }
    renderDetail();
    const over = $('spotOver');
    over.hidden = false; over.classList.add('open');
    const sc = $('spotScroll'); if (sc) sc.scrollTop = 0;
    const dlg = over.querySelector('.spotdlg');
    if (dlg) { try { dlg.focus({ preventScroll: true }); } catch (e) { dlg.focus(); } }
  }
  function closeDetail() {
    const over = $('spotOver');
    if (!over || over.hidden) return;
    over.classList.remove('open'); over.hidden = true;
    detailIdx = -1;
    if (detailLastFocus && detailLastFocus.focus) { try { detailLastFocus.focus({ preventScroll: true }); } catch (e) {} }
  }
  function detailShowOnMap() {
    const i = detailIdx; if (i < 0) return;
    const k = SP_SIDO[i];
    closeDetail();
    if (sd.cur === k) {
      focusSidoSpot(i);
    } else {
      openSido(k, { focus: i });
    }
  }
  function copyText(text, btn) {
    const done = function () {
      if (!btn) return;
      const old = btn.textContent;
      btn.textContent = '복사됨 ✓'; btn.classList.add('done');
      setTimeout(function () { if (btn.isConnected) { btn.textContent = old; btn.classList.remove('done'); } }, 1600);
    };
    const fallback = function () {
      try {
        const ta = document.createElement('textarea');
        ta.value = text; ta.setAttribute('readonly', ''); ta.style.position = 'fixed'; ta.style.top = '-1000px';
        document.body.appendChild(ta); ta.select(); document.execCommand('copy'); document.body.removeChild(ta); done();
      } catch (e) {}
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done).catch(fallback);
    } else fallback();
  }

  /* =====================================================================
     방문 토글 · 공용 갱신
     ===================================================================== */
  function toggleVisit(i) {
    let on;
    if (visited.has(i)) {
      visited.delete(i); on = false;
      try { localStorage.removeItem(VKEY + CID[i]); } catch (e) {}
    } else {
      visited.add(i); on = true;
      try { localStorage.setItem(VKEY + CID[i], '1'); } catch (e) {}
    }
    if (sd.cur >= 0 && SP_SIDO[i] === sd.cur) {
      sd.pulse = { i: i, t0: nowMs(), on: on };
      if (typeof requestAnimationFrame === 'function') requestAnimationFrame(function () { drawSd(); });
    }
    afterVisit(i);
  }
  function afterVisit(changedIdx) {
    recountSido(); recountShown();
    renderNatHead(); renderNatChips(); renderProvGrid(); renderSpotList(); drawNat();
    if (sd.cur >= 0) {
      renderSidoHead(); renderSdChips(); renderSidoGrid(); drawSd();
    }
    renderRank(); renderMe();
    if (detailIdx >= 0 && !$('spotOver').hidden) renderDetail();
  }

  /* =====================================================================
     전국 검색
     ===================================================================== */
  function natSearchMatches(q) {
    const qq = q.trim().toLowerCase();
    const out = [];
    if (!qq) return out;
    for (let i = 0; i < N; i++) {
      const hay = (NAMES[i] + ' ' + GU[SP_GU[i]][0] + ' ' + SIDO[SP_SIDO[i]] + ' ' + (UNIT[i] || '')).toLowerCase();
      if (hay.indexOf(qq) >= 0) out.push(i);
    }
    // 100선 먼저, 그다음 이름 길이 순
    out.sort(function (a, b) { return (T100[b] ? 1 : 0) - (T100[a] ? 1 : 0) || a - b; });
    return out;
  }
  function renderNatSearchList(m) {
    const ul = $('natSearchList');
    const q = ($('natSearch').value || '').trim();
    if (!q) { ul.hidden = true; ul.innerHTML = ''; return; }
    if (!m.length) {
      ul.innerHTML = '<li class="sempty">이 이름의 관광지가 없어요. 다른 낱말로 찾아보세요.</li>';
      ul.hidden = false; return;
    }
    let h = '';
    const lim = Math.min(m.length, 12);
    for (let k = 0; k < lim; k++) {
      const i = m[k];
      h += '<li><button type="button" data-act="pick" data-i="' + i + '">' +
        (T100[i] ? '<span class="srk" aria-hidden="true">🏆</span>' : '<span class="srk" aria-hidden="true"></span>') +
        '<span class="sname">' + esc(NAMES[i]) + '</span>' +
        '<span class="sg">' + esc(whereShort(i)) + '</span>' +
        '</button></li>';
    }
    if (m.length > lim) h += '<li class="sempty">+' + fmt(m.length - lim) + '곳 더 — 검색어를 더 구체적으로 적어 보세요</li>';
    ul.innerHTML = h; ul.hidden = false;
  }

  /* =====================================================================
     정복 현황 (100선 정복 · 시·도별 방문율 순위 · 배지)
     ===================================================================== */
  const TIERS = [
    { name: '첫 발걸음', min: 0 },
    { name: '동네 탐험가', min: 10 },
    { name: '지역 탐험가', min: 40 },
    { name: '전국 유랑객', min: 100 },
    { name: '여행 고수', min: 200 },
    { name: '그랜드 마스터', min: N }
  ];
  const BADGES = [
    { id: 'first', name: '첫 발걸음', desc: '가본 곳 1곳', test: function (s) { return s.v >= 1; } },
    { id: 'ten', name: '10곳 탐험', desc: '가본 곳 10곳', test: function (s) { return s.v >= 10; } },
    { id: 'fifty', name: '50곳 탐험', desc: '가본 곳 50곳', test: function (s) { return s.v >= 50; } },
    { id: 'hundred', name: '100곳 탐험', desc: '가본 곳 100곳', test: function (s) { return s.v >= 100; } },
    { id: 't100_10', name: '100선 입문', desc: '한국관광 100선 10곳', test: function (s) { return s.t100v >= 10; } },
    { id: 't100_50', name: '100선 반정복', desc: '한국관광 100선 50곳', test: function (s) { return s.t100v >= 50; } },
    { id: 't100_all', name: '한국관광 100선 정복', desc: '100선 구성 명소 ' + T100_TOT + '곳 모두', test: function (s) { return s.t100v >= s.t100tot; } },
    { id: 'sido50', name: '지역 정복자', desc: '한 시·도 50% 이상', test: function (s) { return s.maxRate >= 50; } },
    { id: 'all17', name: '전국 한 바퀴', desc: '17개 시·도 모두 1곳 이상', test: function (s) { return s.sidoCount >= 17; } }
  ];
  function tierOf(v) { let ti = 0; for (let k = 0; k < TIERS.length; k++) if (v >= TIERS[k].min) ti = k; return ti; }
  const NICK_KEY = 'kt_lite_nick';
  function getNick() { try { return localStorage.getItem(NICK_KEY) || '나'; } catch (e) { return '나'; } }
  function setNick(n) { try { localStorage.setItem(NICK_KEY, n); } catch (e) {} }
  function unitStats() {
    const out = [];
    for (let u = 0; u < UNITS.length; u++) {
      const list = UNITS[u].idx; let v = 0;
      for (let j = 0; j < list.length; j++) if (visited.has(list[j])) v++;
      out.push({ name: UNITS[u].name, vis: v, tot: list.length, idx: list });
    }
    return out;
  }
  function myStats() {
    const v = visited.size;
    let maxRate = 0, sidoCount = 0, bestRateSido = 0, t100v = 0;
    for (let k = 0; k < 17; k++) {
      const r = SIDO_TOT[k] ? sideVis[k] / SIDO_TOT[k] * 100 : 0;
      if (sideVis[k] > 0) sidoCount++;
      if (r > maxRate) { maxRate = r; bestRateSido = k; }
    }
    for (const i of visited) if (T100[i]) t100v++;
    const units = unitStats();
    let unitsDone = 0;
    for (let u = 0; u < units.length; u++) if (units[u].vis === units[u].tot) unitsDone++;
    return { v: v, pct: N ? v / N * 100 : 0, maxRate: maxRate, sidoCount: sidoCount, bestRateSido: bestRateSido, t100v: t100v, t100tot: T100_TOT, unitsDone: unitsDone, units: units };
  }

  let unitLimit = 12;
  function renderRank() {
    const me = $('lbMe'); if (!me) return;
    const st = myStats();
    const ti = tierOf(st.v), cur = TIERS[ti], nx = TIERS[ti + 1];
    const nick = getNick();
    me.innerHTML =
      '<div class="lbme">' +
      '<div class="lbav" aria-hidden="true">' + esc(nick.slice(0, 1) || '나') + '</div>' +
      '<div class="lbinfo">' +
        '<div class="lbname"><input id="lbNick" class="lbnick" type="text" maxlength="12" value="' + esc(nick) + '" aria-label="닉네임 (이 기기에만 저장)" placeholder="닉네임">' +
        '<span class="lbtier">' + cur.name + '</span></div>' +
        '<p class="lbstat"><b>' + fmt(st.v) + '</b>곳 가봄 · 전국 <b>' + (st.pct > 0 && st.pct < 0.1 ? st.pct.toFixed(2) : st.pct.toFixed(1)) + '%</b>' +
        (nx ? ' · 다음 <b>' + nx.name + '</b>까지 ' + fmt(nx.min - st.v) + '곳' : ' · 최고 등급') + '</p>' +
      '</div></div>' +
      '<div class="lbnotice"><b>이 기기에 저장된 내 기록만 보여 줍니다.</b> 유저 순위 서버는 연결되어 있지 않아요. 가본 곳 표시는 이 기기의 저장 공간에만 남고, 다른 기기나 기존 전체 버전과 섞이지 않습니다.</div>';

    const nickEl = $('lbNick');
    if (nickEl) nickEl.addEventListener('change', function () {
      let n = (nickEl.value || '').trim().slice(0, 12);
      if (!n) n = '나';
      setNick(n); nickEl.value = n;
      renderRank();
    });

    // 100선 정복 요약
    const sum = $('t100Summary');
    if (sum) {
      const p = st.t100tot ? st.t100v / st.t100tot * 100 : 0;
      sum.innerHTML = '<div class="t100sum">' +
        '<div class="ts-top"><b>' + fmt(st.t100v) + ' / ' + fmt(st.t100tot) + '곳</b><span>' + esc((META.tour100 && META.tour100.name) || '2025~2026 한국관광 100선') + '</span></div>' +
        '<div class="bar"><i class="t100bar" style="width:' + p.toFixed(1) + '%"></i></div>' +
        '<p>선정 단위 100곳 가운데 <b>' + st.unitsDone + '곳</b>을 모두 둘러봤어요. 5대 고궁·한강공원처럼 여러 명소를 묶은 선정지는 구성 명소를 모두 가보면 그 단위를 정복한 것으로 셉니다.</p>' +
        '</div>';
    }
    const ul = $('t100Units');
    if (ul) {
      const lim = Math.min(st.units.length, unitLimit);
      let hu = '';
      for (let u = 0; u < lim; u++) {
        const it = st.units[u];
        const cls = it.vis === it.tot ? 'done' : it.vis > 0 ? 'partial' : 'zero';
        hu += '<div class="unitrow ' + cls + '"><span class="un">' + esc(it.name) + '</span><span class="uv">' + it.vis + '/' + it.tot + '</span></div>';
      }
      ul.innerHTML = hu;
      const more = $('t100UnitsMore');
      if (more) {
        const rest = st.units.length - lim;
        if (rest > 0) { more.hidden = false; more.textContent = '100선 선정 단위 더 보기 (남은 ' + rest + '개)'; }
        else more.hidden = true;
      }
    }

    // 시·도별 방문율 순위 (이 기기 기록)
    const sr = $('lbSidoRank'); if (sr) {
      const order = []; for (let k = 0; k < 17; k++) order.push(k);
      order.sort(function (a, b) {
        return (sideVis[b] ? sideVis[b] / SIDO_TOT[b] : 0) - (sideVis[a] ? sideVis[a] / SIDO_TOT[a] : 0) || sideVis[b] - sideVis[a] || a - b;
      });
      let hs = '';
      for (let k = 0; k < 17; k++) {
        const s = order[k], p = SIDO_TOT[s] ? sideVis[s] / SIDO_TOT[s] : 0;
        hs += '<button class="lbrow sido' + (sideVis[s] > 0 ? ' has' : '') + '" type="button" data-sido="' + s + '" aria-label="' + esc(SIDO[s]) + ' 방문율 순위 ' + (k + 1) + '위, ' + SIDO_TOT[s] + '곳 중 ' + sideVis[s] + '곳 방문, ' + pct1(p) + '%">' +
          '<span class="lbrk">' + (k + 1) + '</span><span class="lbsn">' + SHORT[s] + '</span>' +
          '<span class="lbbar"><i style="width:' + pct1(p) + '%"></i></span>' +
          '<span class="lbvc">' + sideVis[s] + '/' + SIDO_TOT[s] + '</span>' +
          '<span class="lbpc">' + pct1(p) + '%</span><span class="lbgo" aria-hidden="true">›</span></button>';
      }
      sr.innerHTML = hs;
    }

    // 배지
    const bg = $('lbBadges'); if (bg) {
      let hb = '';
      for (let k = 0; k < BADGES.length; k++) {
        const on = BADGES[k].test(st);
        hb += '<div class="badge' + (on ? ' on' : '') + '"><b>' + (on ? '✓ ' : '') + esc(BADGES[k].name) + '</b><span>' + esc(BADGES[k].desc) + '</span></div>';
      }
      bg.innerHTML = hb;
    }
  }

  /* =====================================================================
     내 기록
     ===================================================================== */
  let meVisLimit = 15;
  function visitedCardHTML(i) {
    const where = whereShort(i);
    return '<li class="rcard on" data-i="' + i + '">' +
      '<button class="rmain" type="button" data-act="open" data-i="' + i + '" aria-label="' + esc(NAMES[i]) + ' 상세 정보 보기">' +
        '<span class="rc-top"><span class="rc-gu">' + esc(where) + '</span><span class="rc-state">✓ 가본 곳</span></span>' +
        '<span class="rc-name">' + esc(NAMES[i]) + '</span>' +
      '</button>' +
      '<button class="rc-pin" type="button" data-act="open" data-i="' + i + '" aria-label="' + esc(NAMES[i]) + ' 상세 정보 보기">' + PIN_SVG + '</button>' +
      '</li>';
  }
  function recCardHTML(i) {
    const where = whereShort(i);
    return '<li class="rcard off" data-i="' + i + '">' +
      '<div class="rmain">' +
        '<span class="rc-top"><span class="rc-gu">' + esc(where) + '</span></span>' +
        '<span class="rc-name">' + esc(NAMES[i]) + '</span>' +
      '</div>' +
      '<button class="recbtn" type="button" data-act="toggle" data-i="' + i + '" aria-label="' + esc(NAMES[i]) + ' 가본 곳으로 표시">✓ 가봤어요</button>' +
      '</li>';
  }
  const PIN_SVG = '<svg viewBox="0 0 24 24" width="21" height="21" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 21s7-6.2 7-11a7 7 0 1 0-14 0c0 4.8 7 11 7 11z"/><circle cx="12" cy="10" r="2.4"/></svg>';

  function renderMe() {
    const v = visited.size;
    const pct = N ? v / N * 100 : 0;
    const pctStr = (pct > 0 && pct < 0.1) ? pct.toFixed(2) : pct.toFixed(1);
    const ti = tierOf(v), cur = TIERS[ti], nx = TIERS[ti + 1];
    let nextTxt = '', bar = '';
    if (nx) {
      const span = nx.min - cur.min, got = Math.max(0, Math.min(1, (v - cur.min) / span));
      nextTxt = '<p class="hero-next">다음 등급 <b>' + nx.name + '</b>까지 <b class="num">' + fmt(nx.min - v) + '곳</b></p>';
      bar = '<div class="bar" role="progressbar" aria-valuemin="' + cur.min + '" aria-valuemax="' + nx.min + '" aria-valuenow="' + v + '" aria-label="다음 등급까지 진행"><i style="width:' + (got * 100).toFixed(1) + '%"></i></div>';
    } else {
      nextTxt = '<p class="hero-next">최고 등급을 달성했어요 — 라이트 ' + fmt(N) + '곳을 모두 찍었어요!</p>';
    }
    $('meHero').innerHTML =
      '<div class="hero">' +
      '<div class="ring" style="--p:' + pct.toFixed(2) + '"><div class="ringin"><b>' + pctStr + '%</b><span>' + fmt(v) + ' / ' + fmt(N) + '곳</span></div></div>' +
      '<div class="heroinfo">' +
      '<p class="hero-k">내 여행 등급</p>' +
      '<p class="hero-tier">' + cur.name + '</p>' +
      nextTxt + bar +
      '</div></div>' +
      '<p class="honest">한국관광 100선과 지역 대표 명소 ' + fmt(N) + '곳만 골라 담은 간소화 지도예요. 가본 곳 표시는 이 기기의 저장 공간에만 남고, <b>전체 버전(12,820곳)</b>의 기록과도 따로 저장됩니다.</p>';

    const st = SIDO_TOT, sv = sideVis;
    const order = []; for (let k = 0; k < SIDO.length; k++) order.push(k);
    order.sort(function (a, b) { return sv[b] - sv[a] || (sv[b] / st[b]) - (sv[a] / st[a]) || st[b] - st[a]; });
    let hs = '';
    for (let k = 0; k < order.length; k++) {
      const s = order[k], p = st[s] ? sv[s] / st[s] : 0;
      hs += '<button class="sbrow' + (sv[s] > 0 ? ' has' : '') + '" type="button" data-sido="' + s + '" aria-label="' + esc(SIDO[s]) + ': ' + st[s] + '곳 중 ' + sv[s] + '곳 방문, ' + pct1(p) + '% — 눌러서 이 지역만 크게 보기">' +
        '<span class="sbn">' + SHORT[s] + '</span>' +
        '<span class="sbv">' + sv[s] + ' / ' + st[s] + '</span>' +
        '<span class="sbbar"><i style="width:' + pct1(p) + '%"></i></span>' +
        '<span class="sbp">' + pct1(p) + '%</span>' +
        '<span class="sbgo" aria-hidden="true">›</span>' +
        '</button>';
    }
    $('meSido').innerHTML = hs;

    const mine = [];
    for (let i = 0; i < N; i++) if (visited.has(i)) mine.push(i);
    const mv = $('meVisited');
    if (!mine.length) {
      mv.innerHTML = '<li class="sdempty">아직 찍은 관광지가 없어요.<br>지도에서 관광지를 골라 가본 곳을 눌러 보세요.</li>';
    } else {
      let hv = '';
      const lim = Math.min(mine.length, meVisLimit);
      for (let k = 0; k < lim; k++) hv += visitedCardHTML(mine[k]);
      mv.innerHTML = hv;
    }
    const mm = $('meVisitedMore');
    if (mm) {
      const rest = mine.length - Math.min(mine.length, meVisLimit);
      if (rest > 0) { mm.hidden = false; mm.textContent = '가본 곳 더 보기 (남은 ' + fmt(rest) + '곳)'; }
      else mm.hidden = true;
    }

    // 안 가본 추천 10 — 100선을 먼저, 시·도별로 번갈아 골라 전국 곳곳이 섞이게
    const recs = [];
    const cursors = new Array(17).fill(0);
    const pool = []; for (let i = 0; i < N; i++) if (T100[i]) pool.push(i);
    for (let i = 0; i < N; i++) if (!T100[i]) pool.push(i);
    const perSido = []; for (let k = 0; k < 17; k++) perSido.push([]);
    for (let j = 0; j < pool.length; j++) perSido[SP_SIDO[pool[j]]].push(pool[j]);
    let guard = 0;
    while (recs.length < 10 && guard < N) {
      let addedAny = false;
      for (let k = 0; k < 17 && recs.length < 10; k++) {
        const list = perSido[k];
        while (cursors[k] < list.length && visited.has(list[cursors[k]])) cursors[k]++;
        if (cursors[k] < list.length) { recs.push(list[cursors[k]]); cursors[k]++; addedAny = true; guard++; }
      }
      if (!addedAny) break;
    }
    let hr = '';
    for (let k = 0; k < recs.length; k++) hr += recCardHTML(recs[k]);
    $('meRecs').innerHTML = hr || '<li class="sdempty">라이트 ' + fmt(N) + '곳을 모두 찍었어요!</li>';

    const mst = myStats();
    let topSido = -1;
    for (let k = 0; k < SIDO.length; k++) if (sv[k] > 0 && (topSido < 0 || sv[k] > sv[topSido])) topSido = k;
    const guVisited = new Set();
    for (const i of visited) guVisited.add(SP_GU[i]);
    const cards = [];
    if (v > 0) {
      cards.push([fmt(v) + '곳', '전체 ' + fmt(N) + '곳 중 내가 찍은 곳']);
      cards.push([SIDO[topSido] + ' ' + sv[topSido] + '곳', '가장 많이 찍은 시·도']);
      cards.push([SHORT[mst.bestRateSido] + ' ' + pct1(mst.maxRate / 100) + '%', '방문율 1위 시·도']);
      cards.push([fmt(guVisited.size) + '곳', '가본 곳이 있는 시·군·구']);
      cards.push([mst.t100v + ' / ' + mst.t100tot + '곳', '한국관광 100선 가본 곳']);
      cards.push([mst.unitsDone + ' / 100', '100선 선정 단위 정복']);
    } else {
      cards.push(['0곳', '전체 ' + fmt(N) + '곳 중 내가 찍은 곳']);
      cards.push(['—', '가장 많이 찍은 시·도']);
      cards.push(['—', '방문율 1위 시·도']);
      cards.push(['—', '가본 곳이 있는 시·군·구']);
      cards.push(['0 / ' + mst.t100tot + '곳', '한국관광 100선 가본 곳']);
      cards.push(['0 / 100', '100선 선정 단위 정복']);
    }
    let hst = '';
    for (let k = 0; k < cards.length; k++) hst += '<div class="statcard"><b>' + esc(cards[k][0]) + '</b><span>' + esc(cards[k][1]) + '</span></div>';
    $('meStats').innerHTML = hst;
  }

  /* =====================================================================
     화면 전환
     ===================================================================== */
  const state = { tab: 'map' };
  try { const t = sessionStorage.getItem('kt_lite_tab'); if (t === 'map' || t === 'rank' || t === 'me') state.tab = t; } catch (e) {}

  function switchTab(tab) {
    state.tab = tab;
    try { sessionStorage.setItem('kt_lite_tab', tab); } catch (e) {}
    const views = { map: 'view-map', rank: 'view-rank', me: 'view-me' };
    ['map', 'rank', 'me'].forEach(function (k) {
      const el = $(views[k]); if (el) el.classList.toggle('active', k === tab);
    });
    const btns = document.querySelectorAll('#tabbar button');
    for (let k = 0; k < btns.length; k++) {
      const on = btns[k].dataset.tab === tab;
      btns[k].classList.toggle('on', on);
      if (on) btns[k].setAttribute('aria-current', 'page'); else btns[k].removeAttribute('aria-current');
    }
    if (tab === 'map') { if (natResize()) drawNat(); }
    if (tab === 'rank') renderRank();
    if (tab === 'me') renderMe();
  }

  /* =====================================================================
     이벤트
     ===================================================================== */
  function setFilter(f) {
    if (F === f) return;
    F = f;
    natLimit = 12;
    sd.limit = 30;
    recountShown();
    renderNatChips(); renderProvGrid(); renderSpotList(); drawNat();
    if (sd.cur >= 0) { buildSidoGu(); renderSdChips(); renderSidoGrid(); drawSd(); }
  }

  function bind() {
    // 탭바
    $('tabbar').addEventListener('click', function (e) {
      const b = e.target && e.target.closest ? e.target.closest('button[data-tab]') : null;
      if (b) switchTab(b.dataset.tab);
    });

    // 전국 필터 칩
    $('natChips').addEventListener('click', function (e) {
      const b = e.target && e.target.closest ? e.target.closest('.chip') : null;
      if (b) setFilter(b.dataset.f);
    });

    // 전국 관광지 목록
    $('spotList').addEventListener('click', function (e) {
      const b = e.target && e.target.closest ? e.target.closest('[data-act]') : null;
      if (!b) return;
      const i = +b.dataset.i;
      if (b.dataset.act === 'detail') openDetail(i);
      else if (b.dataset.act === 'toggle') toggleVisit(i);
    });
    $('spotListMore').addEventListener('click', function () { natLimit += 24; renderSpotList(); });

    // 전국 검색
    $('natSearch').addEventListener('input', function () {
      const q = $('natSearch').value || '';
      $('natSearchClear').classList.toggle('show', !!q.trim());
      renderNatSearchList(natSearchMatches(q));
    });
    $('natSearchClear').addEventListener('click', function () {
      $('natSearch').value = ''; $('natSearchClear').classList.remove('show');
      $('natSearchList').hidden = true; $('natSearchList').innerHTML = '';
    });
    $('natSearchList').addEventListener('click', function (e) {
      const b = e.target && e.target.closest ? e.target.closest('button[data-act="pick"]') : null;
      if (!b) return;
      const i = +b.dataset.i;
      $('natSearchList').hidden = true;
      openDetail(i);
    });

    // 전국 지도 확대·축소
    $('zoomIn').addEventListener('click', function () { natZoomAt(nat.ax, nat.ay, 1.7); });
    $('zoomOut').addEventListener('click', function () { natZoomAt(nat.ax, nat.ay, 1 / 1.7); });
    $('zoomReset').addEventListener('click', function () { natFitReset(false); });

    nat.cvs.addEventListener('pointerdown', natPointerDown);
    nat.cvs.addEventListener('pointermove', natPointerMove);
    nat.cvs.addEventListener('pointerup', natPointerUp);
    nat.cvs.addEventListener('pointercancel', natPointerUp);
    nat.cvs.addEventListener('wheel', function (e) {
      if (e.preventDefault) e.preventDefault();
      const p = natLocal(e);
      natZoomAt(p.x, p.y, Math.exp(-e.deltaY * 0.0016));
    }, { passive: false });
    nat.cvs.addEventListener('pointermove', function (e) {
      if (e.pointerType !== 'mouse' || e.buttons) return;
      const p = natLocal(e);
      const k = natProvAt(p.x, p.y);
      if (k !== nat.hover) { nat.hover = k; drawNat(); }
    });
    nat.cvs.addEventListener('pointerleave', function () {
      if (nat.hover !== -1) { nat.hover = -1; drawNat(); }
    });

    // 광역단체 칸 그리드(전국)
    $('sidoGrid').addEventListener('click', function (e) {
      const b = e.target && e.target.closest ? e.target.closest('button[data-sido]') : null;
      if (b) openSido(+b.dataset.sido);
    });

    // 광역단체 단독 화면
    $('sdClose').addEventListener('click', closeSido);
    $('sdSearch').addEventListener('input', function () {
      sd.q = $('sdSearch').value || '';
      $('sdSearchClear').classList.toggle('show', !!sd.q.trim());
      sd.limit = 30;
      renderSidoGrid();
    });
    $('sdSearchClear').addEventListener('click', function () {
      sd.q = ''; $('sdSearch').value = ''; $('sdSearchClear').classList.remove('show');
      sd.limit = 30; renderSidoGrid();
    });
    $('sdFilterChips').addEventListener('click', function (e) {
      const b = e.target && e.target.closest ? e.target.closest('.chip') : null;
      if (b) setFilter(b.dataset.f);
    });
    $('sdGu').addEventListener('change', function () {
      sd.gu = +$('sdGu').value; sd.limit = 30;
      renderSidoGrid();
    });
    $('sdSort').addEventListener('change', function () {
      sd.sort = $('sdSort').value; sd.limit = 30;
      renderSidoGrid();
    });
    $('sdGrid').addEventListener('click', function (e) {
      const b = e.target && e.target.closest ? e.target.closest('[data-act]') : null;
      if (!b) return;
      const i = +b.dataset.i;
      if (b.dataset.act === 'detail') { sd.sel = i; openDetail(i); }
      else if (b.dataset.act === 'toggle') toggleVisit(i);
    });
    $('sdMore').addEventListener('click', function () { sd.limit += 30; renderSidoGrid(); });
    $('sdZoomIn').addEventListener('click', function () { sdZoomAt(sd.ax, sd.ay, 1.7); });
    $('sdZoomOut').addEventListener('click', function () { sdZoomAt(sd.ax, sd.ay, 1 / 1.7); });
    $('sdZoomReset').addEventListener('click', function () { sdFitReset(false); });
    sd.cvs.addEventListener('pointerdown', sdPointerDown);
    sd.cvs.addEventListener('pointermove', sdPointerMove);
    sd.cvs.addEventListener('pointerup', sdPointerUp);
    sd.cvs.addEventListener('pointercancel', sdPointerUp);
    sd.cvs.addEventListener('wheel', function (e) {
      if (e.preventDefault) e.preventDefault();
      const p = sdLocal(e);
      sdZoomAt(p.x, p.y, Math.exp(-e.deltaY * 0.0016));
    }, { passive: false });

    // 관광지 상세 바텀시트
    $('spotOver').addEventListener('click', function (e) {
      if (e.target && e.target.closest && e.target.closest('[data-spot-close]')) { closeDetail(); return; }
      if (e.target && e.target.id === 'spotClose') { closeDetail(); return; }
      const b = e.target && e.target.closest ? e.target.closest('[data-act]') : null;
      if (!b) return;
      const act = b.dataset.act;
      const i = b.dataset.i != null ? +b.dataset.i : detailIdx;
      if (act === 'dtoggle') toggleVisit(i);
      else if (act === 'dmap') detailShowOnMap();
      else if (act === 'copy') copyText(b.dataset.copy || '', b);
    });
    document.addEventListener('keydown', function (e) {
      if ((e.key === 'Escape' || e.keyCode === 27) && detailIdx >= 0 && !$('spotOver').hidden) closeDetail();
    });

    // 정복 현황: 시·도별 방문율 순위 행 → 그 지역 드릴다운 / 100선 단위 더 보기
    const lbSido = $('lbSidoRank');
    if (lbSido) lbSido.addEventListener('click', function (e) {
      const b = e.target && e.target.closest ? e.target.closest('.lbrow.sido') : null;
      if (b) openSido(+b.dataset.sido);
    });
    const moreU = $('t100UnitsMore');
    if (moreU) moreU.addEventListener('click', function () { unitLimit += 24; renderRank(); });

    // 내 기록
    $('meSido').addEventListener('click', function (e) {
      const b = e.target && e.target.closest ? e.target.closest('.sbrow') : null;
      if (b) openSido(+b.dataset.sido);
    });
    $('meVisited').addEventListener('click', function (e) {
      const b = e.target && e.target.closest ? e.target.closest('[data-act="open"]') : null;
      if (b) openDetail(+b.dataset.i);
    });
    $('meVisitedMore').addEventListener('click', function () { meVisLimit += 30; renderMe(); });
    $('meRecs').addEventListener('click', function (e) {
      const b = e.target && e.target.closest ? e.target.closest('[data-act="toggle"]') : null;
      if (b) toggleVisit(+b.dataset.i);
    });

    // 창 크기·색 모드·다른 탭에서의 저장 변화
    if (window.addEventListener) window.addEventListener('resize', function () {
      if (state.tab === 'map') { if (natResize()) drawNat(); }
      if (sd.cur >= 0) { sdResize(false); drawSd(); }
    });
    if (window.matchMedia) {
      const mq = window.matchMedia('(prefers-color-scheme: dark)');
      const onScheme = function () { readColors(); renderProvGrid(); drawNat(); if (sd.cur >= 0) drawSd(); };
      if (mq.addEventListener) mq.addEventListener('change', onScheme);
      else if (mq.addListener) mq.addListener(onScheme);
    }
    if (window.addEventListener) window.addEventListener('storage', function (ev) {
      if (!ev || !ev.key || ev.key.indexOf(VKEY) !== 0) return;
      const cid = ev.key.slice(VKEY.length);
      const i = IDX_BY_CID[cid];
      if (i == null) return;
      if (ev.newValue === '1') visited.add(i); else visited.delete(i);
      afterVisit();
    });
  }

  function init() {
    readColors();
    applyStaticLabels();
    bind();
    switchTab(state.tab);
    renderNatAll();
    renderRank();
    renderMe();
    natFitReset(true);
    if (natResize()) drawNat();
    if (document.fonts && document.fonts.ready && document.fonts.ready.then) document.fonts.ready.then(function () { if (nat.W) drawNat(); if (sd.cur >= 0) drawSd(); });
  }

  // 테스트·검증용 내부 노출 (앱 동작에는 영향 없음)
  window.__KT_LITE_DEBUG = {
    visited: visited, nat: nat, sd: sd, N: N, FRAMES: FRAMES, PROV_BY_SIDO: PROV_BY_SIDO, NAT: NAT,
    toggleVisit: toggleVisit, openSido: openSido, closeSido: closeSido, switchTab: switchTab,
    openDetail: openDetail, closeDetail: closeDetail, detailIdx: function () { return detailIdx; },
    setFilter: setFilter, filter: function () { return F; }, passF: passF,
    natResize: natResize, natFitReset: natFitReset, natZoomAt: natZoomAt, drawNat: drawNat, drawSd: drawSd,
    natProvAt: natProvAt, sdHitTest: sdHitTest, sdResize: sdResize, sdFitReset: sdFitReset,
    focusSidoSpot: focusSidoSpot, renderRank: renderRank, renderMe: renderMe,
    renderProvGrid: renderProvGrid, renderSidoGrid: renderSidoGrid, renderNatHead: renderNatHead, renderSidoHead: renderSidoHead,
    renderSpotList: renderSpotList, recountSido: recountSido, recountShown: recountShown, sideVis: sideVis,
    myStats: myStats, CID: CID, T100: T100, UNIT: UNIT,
    provScreen: function (k) { const p = PROV_BY_SIDO[k], q = natToScreen(p.centX, p.centY); return { x: Math.round(q.x), y: Math.round(q.y) }; },
    natToScreen: natToScreen,
    sdSpotScreen: function (i) { const q = sdToScreen(WX[i], WY[i]); return { x: Math.round(q.x), y: Math.round(q.y) }; }
  };

  init();
})();
