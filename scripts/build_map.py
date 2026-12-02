"""從 data/facilities.json 生成 map.html（全園地圖，對齊海洋公園官方地圖站）。

底圖：assets/map/oceanpark-tc.webp（2678×2190，繁中版全園海報）
座標：每個設施的 point {x, y, map_ref}，直接沿用官方地圖站的像素座標系
      （map_config.json: width=2678, height=2190），標記因此落在官方圖上
      對應建築物的位置，不需要另外換算。

執行：python3 scripts/build_map.py
輸出：map.html（單檔，資料內嵌；底圖以相對路徑引用，需與 assets/ 同層）
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data" / "facilities.json"
OUT = ROOT / "map.html"

# 分區順序與色票（沿用官方海報圖例的色系）
ZONE_STYLE = {
    "正門外": ("entrance", "#3F8F5F"),
    "夢幻水都": ("aqua", "#E0A21B"),
    "亞洲動物天地": ("asian", "#D2402F"),
    "威威天地": ("whiskers", "#DE7B33"),
}
ZONE_ORDER = ["正門外", "夢幻水都", "亞洲動物天地", "威威天地"]

SENSORY = [
    ("sound", "聲音"),
    ("light", "光線"),
    ("crowd", "人流"),
    ("enclosed", "封閉感"),
    ("smell", "氣味"),
    ("cold", "溫度"),
    ("wet", "濕滑"),
    ("motion", "動態"),
]

TEMPLATE = r"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>InclusiveGo 全園地圖 | 香港海洋公園</title>
<meta name="description" content="海洋公園全園感官地圖：17 個設施的感官提示與建議動線。">
<style>
  :root{
    --brand:#0d6fd8;
    --ink:#16232e;
    --muted:#5d7080;
    --line:#dfe8ef;
    --shadow:0 6px 20px rgba(16,40,64,.16), 0 1px 3px rgba(16,40,64,.12);
    --shadow-lg:0 18px 46px rgba(16,40,64,.26);
  }
  *{box-sizing:border-box}
  html,body{height:100%;margin:0}
  body{
    font:15px/1.6 "Noto Sans TC","PingFang TC","Microsoft JhengHei",system-ui,-apple-system,sans-serif;
    color:var(--ink);background:#eef4f8;overflow:hidden;
    -webkit-text-size-adjust:100%;
  }
  button{font:inherit;color:inherit;border:0;background:none;cursor:pointer}
  a{color:inherit;text-decoration:none}

  /* ---------- 地圖舞台 ---------- */
  #stage{position:fixed;inset:0;overflow:hidden;touch-action:none;cursor:grab;background:#dcebf5}
  #stage.dragging{cursor:grabbing}
  #world{position:absolute;left:0;top:0;width:2678px;height:2190px;
    transform-origin:0 0;will-change:transform}
  #base{position:absolute;inset:0;width:100%;height:100%;display:block;
    user-select:none;-webkit-user-drag:none;pointer-events:none}
  #routes{position:absolute;inset:0;width:100%;height:100%;pointer-events:none;overflow:visible}
  #routes path{fill:none;stroke:#0b7a5a;stroke-width:5;stroke-dasharray:13 11;
    stroke-linecap:round;opacity:.92;filter:drop-shadow(0 2px 3px rgba(255,255,255,.9))}

  /* ---------- 標記 ---------- */
  .pin{position:absolute;width:0;height:0}
  .pin-in{position:absolute;left:0;top:0;transform:scale(var(--inv,1));
    transform-origin:0 0;white-space:nowrap}
  .dot{position:absolute;left:0;top:0;transform:translate(-50%,-50%);
    display:flex;align-items:center;justify-content:center;
    width:30px;height:30px;border-radius:50%;background:var(--zc);color:#fff;
    font-size:13px;font-weight:700;letter-spacing:.02em;
    border:3px solid #fff;box-shadow:0 3px 10px rgba(10,30,50,.35);
    transition:transform .12s ease}
  .pin:hover .dot{transform:translate(-50%,-50%) scale(1.18)}
  .pin.sel .dot{box-shadow:0 0 0 4px rgba(13,111,216,.35),0 3px 10px rgba(10,30,50,.35)}

  .card{display:none;position:absolute;left:0;bottom:17px;transform:translateX(-50%);
    border-radius:11px;background:#fff;
    box-shadow:var(--shadow);border:1px solid rgba(16,40,64,.07)}
  .card::after{content:"";position:absolute;left:50%;bottom:-7px;margin-left:-7px;
    width:14px;height:14px;background:#fff;border-right:1px solid rgba(16,40,64,.07);
    border-bottom:1px solid rgba(16,40,64,.07);transform:rotate(45deg);border-radius:0 0 3px 0}
  .card-h{display:flex;align-items:center;gap:6px;padding:3px 10px;background:var(--zc);
    color:#fff;font-size:11px;font-weight:600;letter-spacing:.04em;
    border-radius:10px 10px 0 0}
  .card-b{padding:6px 11px 7px;text-align:center}
  .card-n{font-size:13px;font-weight:700;line-height:1.3}
  .card-m{font-size:11px;color:var(--muted);margin-top:1px}

  #world.mode-card .card{display:block}
  #world.mode-card .dot{width:16px;height:16px;border-width:3px;font-size:0}

  /* ---------- 頂部分類 ---------- */
  .topbar{position:fixed;left:0;right:0;top:0;z-index:20;display:flex;gap:10px;
    align-items:flex-start;padding:14px 16px;pointer-events:none;
    background:linear-gradient(to bottom,rgba(255,255,255,.7),rgba(255,255,255,0))}
  .pills{display:flex;gap:8px;flex-wrap:wrap;pointer-events:auto;flex:1 1 auto;min-width:0}
  .pill{display:inline-flex;align-items:center;gap:7px;height:40px;padding:0 15px;
    border-radius:999px;background:#fff;color:#23384a;font-size:14px;font-weight:600;
    box-shadow:0 4px 14px rgba(16,40,64,.14);border:1px solid rgba(16,40,64,.06);
    transition:background .15s,color .15s,transform .12s}
  .pill:hover{transform:translateY(-1px)}
  .pill .sw{width:11px;height:11px;border-radius:50%;background:var(--zc,#0d6fd8);flex:0 0 auto}
  .pill.on{background:var(--brand);color:#fff;box-shadow:0 6px 18px rgba(13,111,216,.36)}
  .pill.on .sw{background:#fff}
  .pill .n{font-weight:500;opacity:.62;font-size:12.5px}
  .pill.on .n{opacity:.8}
  .rightbar{display:flex;gap:8px;pointer-events:auto;flex:0 0 auto}
  .ghost{display:inline-flex;align-items:center;gap:6px;height:40px;padding:0 14px;
    border-radius:999px;background:#fff;font-size:14px;font-weight:600;
    box-shadow:0 4px 14px rgba(16,40,64,.14);border:1px solid rgba(16,40,64,.06)}
  .ghost:hover{color:var(--brand)}
  .ghost.on{background:#0b7a5a;color:#fff;border-color:#0b7a5a}
  .ghost.on:hover{color:#fff}

  /* ---------- 右下控制 ---------- */
  .zoomctl{position:fixed;right:16px;bottom:22px;z-index:20;display:flex;flex-direction:column;gap:10px}
  .zbtn{width:46px;height:46px;border-radius:50%;background:#fff;color:#23384a;
    display:grid;place-items:center;box-shadow:0 6px 18px rgba(16,40,64,.2);
    border:1px solid rgba(16,40,64,.06);font-size:20px;line-height:1}
  .zbtn:hover{color:var(--brand)}
  .zbtn svg{width:21px;height:21px}

  /* ---------- 資訊卡 ---------- */
  .sheet{position:fixed;z-index:30;right:16px;bottom:88px;width:min(344px,calc(100vw - 32px));
    max-height:min(66vh,560px);overflow:auto;background:#fff;border-radius:18px;
    box-shadow:var(--shadow-lg);border:1px solid rgba(16,40,64,.08);
    transform:translateY(14px);opacity:0;pointer-events:none;transition:.18s ease}
  .sheet.on{transform:none;opacity:1;pointer-events:auto}
  .sheet-top{position:sticky;top:0;display:flex;align-items:flex-start;gap:10px;
    padding:14px 14px 10px;background:#fff;border-bottom:1px solid var(--line)}
  .sheet-zone{display:inline-flex;align-items:center;gap:6px;font-size:12px;font-weight:700;
    color:var(--zc);letter-spacing:.03em}
  .sheet-zone i{width:9px;height:9px;border-radius:50%;background:var(--zc);display:block}
  .sheet h2{margin:3px 0 0;font-size:18px;line-height:1.35}
  .sheet-close{margin-left:auto;width:30px;height:30px;border-radius:50%;background:#f1f5f8;
    display:grid;place-items:center;font-size:15px;color:var(--muted);flex:0 0 auto}
  .sheet-body{padding:12px 14px 16px}
  .meta{display:flex;gap:14px;font-size:13px;color:var(--muted);margin-bottom:12px;flex-wrap:wrap}
  .meta b{color:var(--ink);font-weight:700}
  .sens{display:grid;grid-template-columns:52px 1fr;gap:7px 10px;align-items:center;font-size:13px}
  .sens .lab{color:var(--muted)}
  .bar{display:flex;gap:4px}
  .bar i{width:16px;height:7px;border-radius:3px;background:#e6edf3}
  .bar i.f1{background:#7fb894}.bar i.f2{background:#dfc04a}
  .bar i.f3{background:#e08a3c}.bar i.f4{background:#cf4a3d}.bar i.f5{background:#a8241c}
  .story{margin-top:14px;padding-top:12px;border-top:1px solid var(--line);font-size:13.5px;
    line-height:1.75;color:#31465a}
  .story b{display:block;font-size:12px;letter-spacing:.08em;color:var(--muted);margin:10px 0 3px}
  .story b:first-child{margin-top:0}
  .note{margin-top:12px;padding:9px 11px;border-radius:10px;background:#f4f8fb;
    border:1px solid var(--line);font-size:12.5px;color:var(--muted)}

  .hint{position:fixed;left:16px;bottom:22px;z-index:20;display:flex;align-items:center;gap:9px;
    padding:9px 14px;border-radius:999px;background:rgba(255,255,255,.94);
    box-shadow:0 4px 14px rgba(16,40,64,.14);font-size:12.5px;color:var(--muted);
    transition:opacity .3s}
  .hint.gone{opacity:0;pointer-events:none}

  @media (max-width:760px){
    .topbar{padding:10px 10px;gap:6px}
    .pill{height:36px;padding:0 11px;font-size:13px}
    .pill .n{display:none}
    .ghost{height:36px;padding:0 11px;font-size:13px}
    .zbtn{width:42px;height:42px}
    .sheet{right:10px;left:10px;width:auto;bottom:74px;max-height:60vh}
    .hint{display:none}
  }
  @media (prefers-reduced-motion:reduce){*{transition:none!important}}
</style>
</head>
<body>

<div id="stage" aria-label="海洋公園全園地圖">
  <div id="world" class="mode-dot">
    <img id="base" src="assets/map/oceanpark-tc.webp" alt="香港海洋公園全園地圖" draggable="false">
    <svg id="routes" viewBox="0 0 2678 2190" aria-hidden="true"></svg>
    <div id="pins"></div>
  </div>
</div>

<div class="topbar">
  <div class="pills" id="pills" role="group" aria-label="分區篩選"></div>
  <div class="rightbar">
    <button class="ghost" id="routeBtn" type="button" aria-pressed="false">
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.1"
        stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="6" cy="19" r="3"/><path d="M9 19h8.5a3.5 3.5 0 0 0 0-7h-11a3.5 3.5 0 0 1 0-7H15"/><circle cx="18" cy="5" r="3"/></svg>
      <span class="lbl-long">建議動線</span>
    </button>
    <a class="ghost" href="index.html" aria-label="返回行程規劃">
      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"
        stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M15 18l-6-6 6-6"/></svg>
      <span class="lbl-long">行程</span>
    </a>
  </div>
</div>

<div class="zoomctl">
  <button class="zbtn" id="zin" type="button" aria-label="放大">＋</button>
  <button class="zbtn" id="zout" type="button" aria-label="縮小">−</button>
  <button class="zbtn" id="zfit" type="button" aria-label="重設視圖">
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"
      stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
      <path d="M4 9V5a1 1 0 0 1 1-1h4M20 9V5a1 1 0 0 0-1-1h-4M4 15v4a1 1 0 0 0 1 1h4M20 15v4a1 1 0 0 1-1 1h-4"/>
    </svg>
  </button>
</div>

<div class="hint" id="hint">拖曳移動・滾輪或雙指縮放・點標記看感官提示</div>

<aside class="sheet" id="sheet" aria-live="polite"></aside>

<script>
const MAP = __MAP__;
const ZONES = __ZONES__;
const FAC = __FAC__;

const stage = document.getElementById('stage');
const world = document.getElementById('world');
const pins  = document.getElementById('pins');
const routes= document.getElementById('routes');
const sheet = document.getElementById('sheet');
const hint  = document.getElementById('hint');

const zoneOf = Object.fromEntries(ZONES.map(z => [z.name, z]));
const byId = Object.fromEntries(FAC.map(f => [f.id, f]));
let scale = 1, tx = 0, ty = 0, fitScale = 1;
let activeZone = '全部', showRoute = false, selected = null;

/* ---------- 建立標記 ---------- */
const pinEls = new Map();
FAC.forEach((f) => {
  const z = zoneOf[f.zone] || {color:'#0d6fd8'};
  const el = document.createElement('div');
  el.className = 'pin';
  el.style.left = f.x + 'px';
  el.style.top  = f.y + 'px';
  el.style.setProperty('--zc', z.color);
  el.dataset.zone = f.zone;
  el.dataset.id = f.id;
  el.innerHTML =
    '<div class="pin-in">' +
      '<div class="dot">' + f.no + '</div>' +
      '<div class="card">' +
        '<div class="card-h">' + f.zone + '</div>' +
        '<div class="card-b">' +
          '<div class="card-n">' + f.name + '</div>' +
          '<div class="card-m">感官 ' + f.level + '/5 ・ 約 ' + f.dur + '</div>' +
        '</div>' +
      '</div>' +
    '</div>';
  el.addEventListener('click', ev => { ev.stopPropagation(); openSheet(f.id); });
  pins.appendChild(el);
  pinEls.set(f.id, el);
});

/* ---------- 分區膠囊 ---------- */
const pills = document.getElementById('pills');
function pillHTML(id, name, color, count, on) {
  return '<button class="pill' + (on ? ' on' : '') + '" data-zone="' + id + '" style="--zc:' + color + '">' +
    '<span class="sw"></span>' + name + '<span class="n">' + count + '</span></button>';
}
pills.innerHTML =
  pillHTML('全部', '全部', '#0d6fd8', FAC.length, true) +
  ZONES.map(z => pillHTML(z.name, z.name, z.color, z.count, false)).join('');
pills.addEventListener('click', e => {
  const b = e.target.closest('.pill'); if (!b) return;
  activeZone = b.dataset.zone;
  [...pills.children].forEach(p => p.classList.toggle('on', p === b));
  applyFilter();
});

function applyFilter() {
  pinEls.forEach((el, id) => {
    const f = byId[id];
    el.style.display = (activeZone === '全部' || f.zone === activeZone) ? '' : 'none';
  });
  if (selected && activeZone !== '全部' && byId[selected].zone !== activeZone) closeSheet();
}

/* ---------- 視圖 ---------- */
function viewport(){ return { w: stage.clientWidth, h: stage.clientHeight }; }

function clampView() {
  const { w, h } = viewport();
  const iw = MAP.w * scale, ih = MAP.h * scale;
  if (iw <= w) tx = (w - iw) / 2; else tx = Math.min(0, Math.max(w - iw, tx));
  if (ih <= h) ty = (h - ih) / 2; else ty = Math.min(0, Math.max(h - ih, ty));
}

function apply() {
  clampView();
  world.style.transform = 'translate(' + tx + 'px,' + ty + 'px) scale(' + scale + ')';
  world.style.setProperty('--inv', (1 / scale).toFixed(4));
  world.classList.toggle('mode-card', scale / fitScale >= 1.28);
}

function fit() {
  const { w, h } = viewport();
  fitScale = Math.max(w / MAP.w, h / MAP.h);   // cover：滿版，不留邊
  scale = fitScale;
  tx = (w - MAP.w * scale) / 2;
  ty = (h - MAP.h * scale) / 2;
  apply();
}

function zoomAt(px, py, factor) {
  const next = Math.min(fitScale * 6, Math.max(fitScale * 0.85, scale * factor));
  if (Math.abs(next - scale) < 1e-6) return;
  const k = next / scale;
  tx = px - (px - tx) * k;
  ty = py - (py - ty) * k;
  scale = next;
  apply();
}

document.getElementById('zin').onclick  = () => { const v = viewport(); zoomAt(v.w/2, v.h/2, 1.35); };
document.getElementById('zout').onclick = () => { const v = viewport(); zoomAt(v.w/2, v.h/2, 1/1.35); };
document.getElementById('zfit').onclick = fit;

stage.addEventListener('wheel', e => {
  e.preventDefault();
  const r = stage.getBoundingClientRect();
  zoomAt(e.clientX - r.left, e.clientY - r.top, Math.exp(-e.deltaY * 0.0016));
}, { passive: false });

/* 拖曳 / 雙指縮放 */
const pts = new Map();
let lastDist = 0, moved = 0;

stage.addEventListener('pointerdown', e => {
  if (e.target.closest('.pin')) return;
  stage.setPointerCapture(e.pointerId);
  pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
  moved = 0;
  stage.classList.add('dragging');
  if (pts.size === 2) lastDist = dist2();
});
stage.addEventListener('pointermove', e => {
  if (!pts.has(e.pointerId)) return;
  const prev = pts.get(e.pointerId);
  pts.set(e.pointerId, { x: e.clientX, y: e.clientY });
  if (pts.size === 1) {
    tx += e.clientX - prev.x;
    ty += e.clientY - prev.y;
    moved += Math.abs(e.clientX - prev.x) + Math.abs(e.clientY - prev.y);
    apply();
  } else if (pts.size === 2) {
    const d = dist2();
    if (lastDist > 0) {
      const r = stage.getBoundingClientRect();
      const [a, b] = [...pts.values()];
      zoomAt((a.x + b.x) / 2 - r.left, (a.y + b.y) / 2 - r.top, d / lastDist);
    }
    lastDist = d;
  }
});
function endPointer(e) {
  pts.delete(e.pointerId);
  if (pts.size < 2) lastDist = 0;
  if (!pts.size) stage.classList.remove('dragging');
}
stage.addEventListener('pointerup', endPointer);
stage.addEventListener('pointercancel', endPointer);
function dist2() {
  const [a, b] = [...pts.values()];
  return Math.hypot(a.x - b.x, a.y - b.y);
}
stage.addEventListener('dblclick', e => {
  const r = stage.getBoundingClientRect();
  zoomAt(e.clientX - r.left, e.clientY - r.top, 1.6);
});

/* ---------- 建議動線 ---------- */
const routeBtn = document.getElementById('routeBtn');
routeBtn.onclick = () => {
  showRoute = !showRoute;
  routeBtn.classList.toggle('on', showRoute);
  routeBtn.setAttribute('aria-pressed', String(showRoute));
  drawRoute();
};
function drawRoute() {
  routes.innerHTML = '';
  if (!showRoute) return;
  const order = FAC.filter(f => f.route).sort((a, b) => a.route - b.route);
  if (order.length < 2) return;
  const d = order.map((f, i) => (i ? 'L' : 'M') + f.x + ' ' + f.y).join(' ');
  const p = document.createElementNS('http://www.w3.org/2000/svg', 'path');
  p.setAttribute('d', d);
  routes.appendChild(p);
}

/* ---------- 資訊卡 ---------- */
function bar(v) {
  return '<span class="bar">' + [1,2,3,4,5].map(i =>
    '<i class="' + (i <= v ? 'f' + v : '') + '"></i>').join('') + '</span>';
}
function openSheet(id) {
  const f = byId[id]; if (!f) return;
  selected = id;
  pinEls.forEach((el, key) => el.classList.toggle('sel', key === id));
  const z = zoneOf[f.zone] || {color:'#0d6fd8'};
  sheet.innerHTML =
    '<div class="sheet-top" style="--zc:' + z.color + '">' +
      '<div><span class="sheet-zone"><i></i>' + f.zone + '</span><h2>' + f.name + '</h2></div>' +
      '<button class="sheet-close" id="sheetClose" aria-label="關閉">✕</button>' +
    '</div>' +
    '<div class="sheet-body">' +
      '<div class="meta"><span>建議停留 <b>' + f.dur + '</b></span>' +
        '<span>步行銜接 <b>' + (f.walk != null ? f.walk + ' 分鐘' : '—') + '</b></span></div>' +
      '<div class="sens">' +
        f.sens.map(s => '<span class="lab">' + s[0] + '</span>' + bar(s[1])).join('') +
      '</div>' +
      '<div class="story">' +
        '<b>會發生什麼</b>' + f.story.experience +
        '<b>可以先準備</b>' + f.story.prep +
      '</div>' +
      '<div class="note">無障礙設施仍在與公園核實，未確認前不標示「可直達」或「設有安靜空間」。</div>' +
    '</div>';
  sheet.classList.add('on');
  document.getElementById('sheetClose').onclick = closeSheet;
  panTo(f.x, f.y);
}
function panTo(x, y) {
  const { w, h } = viewport();
  const target = Math.max(scale, fitScale * 1.9);
  if (target > scale) {
    const k = target / scale;
    tx = w / 2 - (x * scale) * k;
    ty = h / 2 - (y * scale) * k;
    scale = target;
  } else {
    tx = w / 2 - x * scale;
    ty = h / 2 - y * scale;
  }
  apply();
}
function closeSheet() {
  sheet.classList.remove('on');
  selected = null;
  pinEls.forEach(el => el.classList.remove('sel'));
}
stage.addEventListener('click', e => {
  if (moved > 6) return;
  if (!e.target.closest('.pin')) closeSheet();
});

/* ---------- 啟動 ---------- */
window.addEventListener('resize', () => { fit(); });
fit();
setTimeout(() => hint.classList.add('gone'), 7000);
window.addEventListener('keydown', e => {
  const v = viewport();
  if (e.key === '+' || e.key === '=') zoomAt(v.w/2, v.h/2, 1.3);
  if (e.key === '-') zoomAt(v.w/2, v.h/2, 1/1.3);
  if (e.key === '0') fit();
  if (e.key === 'Escape') closeSheet();
});
</script>
</body>
</html>
"""


def build() -> str:
    raw = json.loads(DATA.read_text(encoding="utf-8"))
    facilities = raw["facilities"]

    zones = []
    for name in ZONE_ORDER:
        members = [f for f in facilities if f["zone"] == name]
        if not members:
            continue
        zid, color = ZONE_STYLE[name]
        zones.append({"id": zid, "name": name, "color": color, "count": len(members)})

    payload = []
    for f in facilities:
        point = f["point"]
        sens = f["sensory"]
        dur = f["duration"]
        payload.append({
            "id": f["id"],
            "name": f["name"],
            "zone": f["zone"],
            "x": point["x"],
            "y": point["y"],
            "dur": f"{dur['min']}–{dur['max']} 分鐘",
            "walk": f.get("walk_min"),
            "route": f.get("legacy_rank"),
            "level": max(sens.values()),
            "sens": [[label, sens[key]] for key, label in SENSORY],
            "story": {
                "experience": f["story"]["experience"],
                "prep": f["story"]["prep"],
            },
        })
    payload.sort(key=lambda item: (ZONE_ORDER.index(item["zone"]), item["route"] or 99))
    for i, item in enumerate(payload, 1):
        item["no"] = i

    map_meta = {"w": 2678, "h": 2190, "src": "assets/map/oceanpark-tc.webp"}

    def dump(obj):
        return json.dumps(obj, ensure_ascii=False, separators=(",", ":"))

    return (TEMPLATE
            .replace("__MAP__", dump(map_meta))
            .replace("__ZONES__", dump(zones))
            .replace("__FAC__", dump(payload)))


def main() -> None:
    html = build()
    OUT.write_text(html, encoding="utf-8")
    print(f"已生成 {OUT.name}：{len(html):,} 字元")


if __name__ == "__main__":
    main()
