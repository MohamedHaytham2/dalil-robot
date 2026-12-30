const $ = (s) => document.querySelector(s);
const AR = {
  tagline: 'روبوت مرشد الحرم',
  eyebrow: 'أرضية الحرم · ٧٢ × ٤٨ خلية بمقياس ٠.٥ م',
  h1: 'ابعته لأي مكان.<br>وهو يلاقي الطريق.',
  lede: 'اختار غرفة، اضغط روّح، وشوف الروبوت بيمشي على الخطة اللي رسمها. حطّ حيطة في وشه وهو بيمشي، وهيخطط من جديد على طول من غير ما يبدأ من الأول.',
  m1k: 'وقت التخطيط', m2k: 'A* مقابل ديكسترا', m2u: 'مقابل ١٤٣٧ عقدة', m3k: 'جولات كاملة',
  plantitle: 'منظر الخطة', planhint: 'تلات ممرات، اتناشر غرفة، روبوت واحد',
  modegoal: 'الوجهة', modewall: 'حطّ حيطة',
  lgpath: 'المسار المخطط', lgdriven: 'اللي مشيه', lgwall: 'حيطة جديدة',
  constitle: 'لوحة التحكم', ready: 'جاهز', dests: 'الوجهات',
  go: 'روّح', pause: 'إيقاف', reset: 'من الأول',
  speed: 'السرعة',
  t1: 'المسافة المخططة', t2: 'الخط المستقيم', t3: 'العقد المفتوحة', t4: 'آخر تخطيط', t5: 'إعادات التخطيط',
  pillgoal: 'وجهة', pillwall: 'حيطة',
  foot: 'أرضية الحرم مرسومة بالإيد، ٣٤٥٦ خلية بمقياس ٠.٥ م. المخطط A* على شبكة ثمانية الاتجاهات من غير قص الأركان، والأرقام فوق من results.json، مقاسة على ٢٠٠ زوج بداية ونهاية ببذرة ثابتة.',
  noPath: 'مفيش طريق',
  planning: 'بيخطط',
  driving: 'بيمشي',
  arrived: 'وصل',
  blocked: 'الطريق مسدود، بيعيد التخطيط',
};
const EN = {};

let MAP = null;
let path = [];
let driven = [];
let walls = new Set();
let goalId = null;
let goalCell = null;
let playing = false;
let pos = 0;          // index along path (float)
let replans = 0;
let mode = 'goal';
let lastFrame = 0;
let ctx, cv;

function t(k) {
  return document.body.classList.contains('ar') ? (AR[k] || EN[k] || k) : (EN[k] || k);
}

function applyLang(lang) {
  const ar = lang === 'ar';
  document.body.classList.toggle('ar', ar);
  document.documentElement.lang = ar ? 'ar' : 'en';
  document.documentElement.dir = ar ? 'rtl' : 'ltr';
  document.querySelectorAll('[data-i]').forEach((el) => {
    const k = el.dataset.i;
    const v = ar ? AR[k] : EN[k];
    if (v) el.innerHTML = v;
  });
  $('#en').classList.toggle('on', !ar);
  $('#ar').classList.toggle('on', ar);
  renderRooms();
  setStatus($('#status').dataset.key || 'ready');
  draw();
}

function setStatus(key, extra) {
  const el = $('#status');
  el.dataset.key = key;
  let label = t(key);
  if (extra) label += ' · ' + extra;
  el.textContent = label;
}

async function boot() {
  cv = $('#cv');
  ctx = cv.getContext('2d');
  const res = await fetch('/api/map');
  MAP = await res.json();
  document.querySelectorAll('[data-i]').forEach((el) => { EN[el.dataset.i] = el.innerHTML; });
  EN.pillwall = 'wall'; EN.noPath = 'no path'; EN.planning = 'planning'; EN.driving = 'driving';
  EN.arrived = 'arrived'; EN.blocked = 'path blocked, replanning';
  renderRooms();
  sizeCanvas();
  await plan();
  requestAnimationFrame(loop);
}

function sizeCanvas() {
  const box = cv.parentElement.getBoundingClientRect();
  const dpr = window.devicePixelRatio || 1;
  const w = Math.max(320, box.width - 2);
  const h = Math.round(w * (MAP.h / MAP.w));
  cv.style.height = h + 'px';
  cv.width = Math.round(w * dpr);
  cv.height = Math.round(h * dpr);
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
}

function scale() {
  const w = cv.clientWidth;
  return Math.min(w / MAP.w, (w * (MAP.h / MAP.w)) / MAP.h);
}

function renderRooms() {
  const box = $('#rooms');
  box.innerHTML = '';
  MAP.rooms.forEach((r) => {
    const b = document.createElement('button');
    b.type = 'button';
    b.dataset.id = r.id;
    b.className = r.id === goalId ? 'on' : '';
    b.textContent = document.body.classList.contains('ar') ? r.ar : r.en;
    b.addEventListener('click', () => {
      goalId = r.id;
      goalCell = r.cell;
      walls.clear();
      replans = 0;
      $('#tReplans').textContent = '0';
      playing = false;
      pos = 0;
      renderRooms();
      plan();
    });
    box.appendChild(b);
  });
}

async function plan(keepProgress) {
  if (!goalCell) return;
  setStatus('planning');
  const res = await fetch('/api/plan', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ goal: goalCell, blocked: [...walls].map((k) => k.split(',').map(Number)) }),
  });
  const data = await res.json();
  if (!data.ok) {
    path = [];
    setStatus('noPath');
    draw();
    return;
  }
  path = data.path;
  window.__path = path;
  if (!keepProgress) { driven = [path[0]]; pos = 0; }
  else { driven = driven.concat([]); pos = Math.min(pos, path.length - 1); }
  setNum('#tDist', data.dist_m.toFixed(1) + ' m');
  setNum('#tStraight', data.straight_m.toFixed(1) + ' m');
  setNum('#tNodes', data.expanded.toLocaleString('en-US'));
  setNum('#tMs', data.ms.toFixed(2) + ' ms');
  setStatus(playing ? 'driving' : 'ready');
  draw();
}

function setNum(sel, text) {
  $(sel).innerHTML = '<bdi>' + text + '</bdi>';
}

function cellCenter(x, y) {
  const s = scale();
  return [(x + 0.5) * s, (y + 0.5) * s];
}

function draw() {
  if (!MAP) return;
  const s = scale();
  const w = MAP.w * s, h = MAP.h * s;
  ctx.clearRect(0, 0, w, h);

  // floor
  ctx.fillStyle = '#0a0f14';
  ctx.fillRect(0, 0, w, h);
  for (let y = 0; y < MAP.h; y++) {
    const row = MAP.grid[y];
    for (let x = 0; x < MAP.w; x++) {
      if (row[x] === '0') {
        ctx.fillStyle = 'rgba(148,175,196,.17)';
        ctx.fillRect(x * s, y * s, s, s);
      }
    }
  }
  // room labels
  if (s >= 7) {
    ctx.font = '600 ' + Math.max(8, Math.min(11, s * 0.95)) + 'px Almarai, system-ui, sans-serif';
    ctx.textAlign = 'center';
    ctx.textBaseline = 'middle';
    const ar = document.body.classList.contains('ar');
    MAP.rooms.forEach((r) => {
      const [cx, cy] = cellCenter(r.cell[0], r.cell[1]);
      ctx.fillStyle = 'rgba(232,238,244,.5)';
      ctx.fillText(ar ? r.ar : r.en, cx, cy);
    });
  }

  // injected walls
  walls.forEach((k) => {
    const [x, y] = k.split(',').map(Number);
    ctx.fillStyle = 'rgba(240,160,106,.9)';
    ctx.fillRect(x * s, y * s, s, s);
  });

  // planned path
  if (path.length > 1) {
    ctx.lineWidth = Math.max(2, s * 0.5);
    ctx.strokeStyle = 'rgba(79,224,192,.55)';
    ctx.setLineDash([6, 5]);
    ctx.beginPath();
    path.forEach((p, i) => {
      const [cx, cy] = cellCenter(p[0], p[1]);
      if (i === 0) ctx.moveTo(cx, cy); else ctx.lineTo(cx, cy);
    });
    ctx.stroke();
    ctx.setLineDash([]);
  }

  // driven trail
  if (driven.length > 1) {
    ctx.lineWidth = Math.max(2, s * 0.42);
    ctx.strokeStyle = '#9fb4c6';
    ctx.beginPath();
    driven.forEach((p, i) => {
      const [cx, cy] = cellCenter(p[0], p[1]);
      if (i === 0) ctx.moveTo(cx, cy); else ctx.lineTo(cx, cy);
    });
    ctx.stroke();
  }

  // goal marker
  if (goalCell) {
    const [gx, gy] = cellCenter(goalCell[0], goalCell[1]);
    ctx.strokeStyle = 'rgba(79,224,192,.85)';
    ctx.lineWidth = 1.6;
    ctx.beginPath();
    ctx.arc(gx, gy, Math.max(5, s * 1.1), 0, Math.PI * 2);
    ctx.stroke();
  }

  // robot
  if (path.length) {
    const i = Math.min(path.length - 1, Math.floor(pos));
    const [rx, ry] = cellCenter(path[i][0], path[i][1]);
    const j = Math.min(path.length - 1, i + 1);
    const ang = Math.atan2(path[j][1] - path[i][1], path[j][0] - path[i][0]);
    ctx.save();
    ctx.translate(rx, ry);
    ctx.rotate(ang);
    ctx.fillStyle = '#4fe0c0';
    ctx.beginPath();
    ctx.moveTo(s * 0.95, 0);
    ctx.lineTo(-s * 0.6, s * 0.62);
    ctx.lineTo(-s * 0.6, -s * 0.62);
    ctx.closePath();
    ctx.fill();
    ctx.restore();
  }
}

function loop(ts) {
  if (!lastFrame) lastFrame = ts;
  const dt = Math.min(64, ts - lastFrame) / 1000;
  lastFrame = ts;
  if (playing && path.length > 1) {
    const speed = Number($('#speed').value);
    pos += dt * (2 + speed * 2.6);
    const i = Math.min(path.length - 1, Math.floor(pos));
    // blocked ahead by an injected wall? replan from here
    const ahead = path[Math.min(path.length - 1, i + 1)];
    if (walls.has(ahead[0] + ',' + ahead[1])) {
      playing = false;
      replans += 1;
      $('#tReplans').textContent = String(replans);
      setStatus('blocked');
      const cur = path[i];
      driven = driven.concat(path.slice(0, i + 1));
      fetch('/api/plan', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ goal: goalCell, blocked: [...walls].map((k) => k.split(',').map(Number)) }),
      }).then((r) => r.json()).then((data) => {
        if (!data.ok) { setStatus('noPath'); path = []; draw(); return; }
        path = data.path;
        pos = 0;
        driven = [path[0]];
        setNum('#tDist', data.dist_m.toFixed(1) + ' m');
        setNum('#tNodes', data.expanded.toLocaleString('en-US'));
        setNum('#tMs', data.ms.toFixed(2) + ' ms');
        setStatus('driving');
        playing = true;
        draw();
      });
    } else {
      driven[driven.length - 1] = path[i];
      if (pos >= path.length - 1) {
        playing = false;
        pos = path.length - 1;
        $('#pause').disabled = true;
        $('#go').disabled = false;
        setStatus('arrived');
      }
    }
    draw();
  }
  requestAnimationFrame(loop);
}

function canvasCell(ev) {
  const r = cv.getBoundingClientRect();
  const s = scale();
  const x = Math.floor((ev.clientX - r.left) / s);
  const y = Math.floor((ev.clientY - r.top) / s);
  return [x, y];
}

$('#cv').addEventListener('click', (ev) => {
  if (mode !== 'wall' || !MAP) return;
  const [x, y] = canvasCell(ev);
  if (x < 0 || y < 0 || x >= MAP.w || y >= MAP.h) return;
  const k = x + ',' + y;
  if (walls.has(k)) walls.delete(k); else walls.add(k);
  if (playing) { draw(); } else { plan(true); }
});

$('#mode-goal').addEventListener('click', () => setMode('goal'));
$('#mode-wall').addEventListener('click', () => setMode('wall'));
function setMode(m) {
  mode = m;
  $('#mode-goal').classList.toggle('on', m === 'goal');
  $('#mode-wall').classList.toggle('on', m === 'wall');
  $('#modePill').dataset.i = m === 'goal' ? 'pillgoal' : 'pillwall';
  $('#modePill').textContent = t(m === 'goal' ? 'pillgoal' : 'pillwall');
  cv.style.cursor = m === 'wall' ? 'crosshair' : 'default';
}

$('#go').addEventListener('click', () => {
  if (!path.length) return;
  if (pos >= path.length - 1) { pos = 0; driven = [path[0]]; }
  playing = true;
  $('#pause').disabled = false;
  $('#go').disabled = true;
  setStatus('driving');
});
$('#pause').addEventListener('click', () => {
  playing = false;
  $('#pause').disabled = true;
  $('#go').disabled = false;
  setStatus('ready');
});
$('#reset').addEventListener('click', () => {
  playing = false;
  pos = 0;
  driven = path.length ? [path[0]] : [];
  walls.clear();
  replans = 0;
  $('#tReplans').textContent = '0';
  $('#pause').disabled = true;
  $('#go').disabled = false;
  plan();
});
$('#speed').addEventListener('input', (e) => { $('#speedOut').textContent = e.target.value + '×'; });
$('#en').addEventListener('click', () => applyLang('en'));
$('#ar').addEventListener('click', () => applyLang('ar'));
window.addEventListener('resize', () => { if (MAP) { sizeCanvas(); draw(); } });

boot();
