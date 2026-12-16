/* PSX Risk Watch — plain JS + Plotly. No frameworks. */
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) =>
  ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

const COMPANIES = {
  OGDC: ['Oil & Gas Development Co.', 'Energy'], PPL: ['Pakistan Petroleum', 'Energy'],
  POL: ['Pakistan Oilfields', 'Energy'], HBL: ['Habib Bank', 'Banking'],
  MEBL: ['Meezan Bank', 'Banking'], UBL: ['United Bank', 'Banking'], MCB: ['MCB Bank', 'Banking'],
  LUCK: ['Lucky Cement', 'Cement'], MLCF: ['Maple Leaf Cement', 'Cement'],
  DGKC: ['D.G. Khan Cement', 'Cement'], FFC: ['Fauji Fertilizer', 'Fertilizer'],
  EFERT: ['Engro Fertilizers', 'Fertilizer'], SYS: ['Systems Limited', 'Technology'],
  TRG: ['TRG Pakistan', 'Technology'], HUBC: ['Hub Power', 'Power'],
};
const RISK = {
  High: { label: 'High risk', order: 3 },
  Medium: { label: 'Medium risk', order: 2 },
  Low: { label: 'Low risk', order: 1 },
};
const state = { board: null, filter: 'All', sort: 'risk', query: '', latest: null, minDate: null,
  history: {}, range: 126, selected: null };

/* ---------- formatting ---------- */
const money = (v) => 'Rs ' + Number(v).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const pct = (v, d = 1) => (v >= 0 ? '+' : '−') + Math.abs(v).toFixed(d) + '%';
const absPct = (v, d = 1) => Math.abs(v * 100).toFixed(d) + '%';
const prettyDate = (iso, long = true) => new Date(iso + 'T00:00:00').toLocaleDateString('en-GB',
  long ? { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' } : { day: 'numeric', month: 'short', year: 'numeric' });
const css = (name) => getComputedStyle(document.documentElement).getPropertyValue(name).trim();

function chg(v) {
  if (v == null) return '';
  const cls = v > 0.005 ? 'up' : v < -0.005 ? 'down' : 'flat';
  const arrow = cls === 'up' ? '▲' : cls === 'down' ? '▼' : '•';
  return `<span class="chg ${cls} num">${arrow} ${Math.abs(v).toFixed(2)}%</span>`;
}

function sparkline(values, color) {
  if (!values || values.length < 2) return '';
  const w = 104, h = 40, min = Math.min(...values), max = Math.max(...values), span = max - min || 1;
  const pts = values.map((v, i) => `${(i / (values.length - 1) * w).toFixed(1)},${(h - 4 - (v - min) / span * (h - 8)).toFixed(1)}`);
  const last = pts[pts.length - 1].split(',');
  return `<svg class="spark" viewBox="0 0 ${w} ${h}" aria-hidden="true">
    <polyline points="${pts.join(' ')}" fill="none" stroke="${color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>
    <circle cx="${last[0]}" cy="${last[1]}" r="3" fill="${color}"/></svg>`;
}

/* ---------- plain-language explanations ---------- */
const WIN = { 1: 'today', 5: 'over the past week', 10: 'over the past 2 weeks', 20: 'over the past month' };
function describeClue(f) {
  const v = f.value, dev = f.deviation_from_training_median, n = parseInt((f.feature.match(/\d+/) || [0])[0], 10);
  const above = dev > 0;
  let text, icon = above ? '↑' : '↓';
  switch (true) {
    case f.feature.startsWith('ret_'):
      text = `${v >= 0 ? 'Up' : 'Down'} ${absPct(v)} ${WIN[n] || `over ${n} days`}`; icon = v >= 0 ? '↑' : '↓'; break;
    case f.feature.startsWith('vol_'):
      text = `Its price has been swinging ${above ? 'more' : 'less'} than usual lately (about ${absPct(v)} a day)`; break;
    case f.feature.startsWith('drawdown_'):
      text = Math.abs(v) < 0.0005 ? `Trading at its highest price of the past ${n === 20 ? 'month' : '3 months'}`
        : `${absPct(v)} below its highest price of the past ${n === 20 ? 'month' : '3 months'}`; icon = '↓'; break;
    case f.feature.startsWith('close_sma'):
      text = `${absPct(v)} ${v >= 0 ? 'above' : 'below'} its average price of the last ${n} days`; icon = v >= 0 ? '↑' : '↓'; break;
    case f.feature === 'rsi_14':
      text = v > 70 ? 'Has been rising unusually fast lately' : v < 30 ? 'Has been falling unusually fast lately'
        : v >= 50 ? 'Has had mild upward momentum lately' : 'Has had mild downward momentum lately'; break;
    case f.feature === 'volume_ratio_20':
      text = `Trading is ${above ? 'busier' : 'quieter'} than usual (${v.toFixed(1)}× its normal level)`; break;
    case f.feature === 'volume_change_5':
      text = `Trading activity is ${v >= 0 ? 'up' : 'down'} ${absPct(v, 0)} compared with a week ago`; icon = v >= 0 ? '↑' : '↓'; break;
    case f.feature === 'mkt_ret_1d':
      text = `The overall market ${v >= 0 ? 'rose' : 'fell'} ${absPct(v)} that day`; icon = v >= 0 ? '↑' : '↓'; break;
    case f.feature === 'mkt_vol_20':
      text = `The overall market has been ${above ? 'choppier' : 'calmer'} than usual`; break;
    default: text = f.feature.replace(/_/g, ' ');
  }
  return { text, icon };
}

function verdict(body) {
  const c = body.predicted_class, p = body.high_risk_percent;
  if (c === 'High') return ['Higher risk right now',
    `A sharp drop of 5% or more is a real possibility in the next 5 trading days (${p.toFixed(0)}% chance).`];
  if (c === 'Medium') return ['Worth keeping an eye on',
    `A moderate dip of 2–5% is the most likely outcome over the next 5 trading days. The chance of a drop of 5% or more is ${p.toFixed(0)}%.`];
  return ['Looks fairly calm',
    `A sharp drop looks unlikely over the next 5 trading days (${p.toFixed(0)}% chance of a drop of 5% or more).`];
}

/* ---------- board ---------- */
async function getJSON(url) {
  const r = await fetch(url);
  let body = null;
  try { body = await r.json(); } catch (_) { /* non-JSON error */ }
  if (!r.ok) throw Object.assign(new Error(body?.detail || `Request failed (${r.status})`), { status: r.status });
  return body;
}

function showNotice(text, kind = '') {
  const n = $('notice');
  if (!text) { n.hidden = true; return; }
  n.hidden = false; n.className = 'notice ' + kind; n.textContent = text;
}

function skeletons() {
  $('grid').innerHTML = Array.from({ length: 15 }, () => '<div class="sk"></div>').join('');
}

async function loadBoard(date) {
  skeletons();
  try {
    const board = await getJSON('/api/board' + (date ? `?date=${date}` : ''));
    state.board = board;
    if (!date) state.latest = board.date;
    $('date').value = board.date;
    $('latest').hidden = board.date === state.latest;
    renderHero(); renderWatch(); renderGrid(); renderNotice();
    const m = board.model;
    $('model-note').textContent = `PSX Risk Watch · student project (CS351) · model ${m.version}` +
      (m.learned_through ? `, learned from prices up to ${prettyDate(m.learned_through, false)}` : '');
    return true;
  } catch (e) {
    if (state.board && e.status === 422) { showNotice(e.message.replace(/^No trading session on .*/, 'The market was closed that day. Try a weekday.'), 'error'); $('date').value = state.board.date; renderGrid(); return false; }
    $('grid').innerHTML = '';
    showNotice(e.status === 503 ? "The data isn't loaded yet. Ask whoever runs this app to refresh the data and restart it."
      : 'Something went wrong loading the stocks. Please try again in a moment.', 'error');
    $('headline').textContent = 'We couldn’t load the stocks';
    return false;
  }
}

function renderNotice() {
  const b = state.board;
  if (b.date !== state.latest && b.in_sample) {
    showNotice('You’re looking at a past day. The model already learned from this period, so this is a demo of how it works, not a fair test of how good it is.');
  } else if (b.date !== state.latest) {
    showNotice('You’re looking at a past day, one the model hadn’t seen when it was trained.', 'fresh');
  } else if (b.in_sample === false) {
    showNotice('These are live ratings for the newest days. They come after the model’s learning period, so the model has never been shown how these days turned out.', 'fresh');
  } else showNotice('');
}

/* the most important thing, straight at the top: the 3 stocks most likely to drop */
function renderWatch() {
  const b = state.board, isLatest = b.date === state.latest;
  const top = b.stocks.filter((s) => s.prediction)
    .sort((a, c) => c.high_risk_percent - a.high_risk_percent).slice(0, 3);
  $('watch-title').textContent = isLatest ? 'Highest risk right now' : 'Highest risk on this day';
  $('watch-list').innerHTML = top.map((s, i) => {
    const name = (COMPANIES[s.ticker] || [s.ticker])[0];
    return `<li><button class="watch-row" data-ticker="${s.ticker}" style="--i:${i}"
        aria-label="${esc(name)} (${s.ticker}): ${RISK[s.prediction].label}, ${s.high_risk_percent.toFixed(0)}% chance of a big drop. Open details.">
      <span class="rank">${i + 1}</span>
      <span class="wr-main"><b>${s.ticker}</b><small>${esc(name)}</small></span>
      <span class="pill ${s.prediction}">${RISK[s.prediction].label}</span>
      <span class="wr-pct num ${s.prediction}">${s.high_risk_percent.toFixed(0)}%</span>
      <span class="wr-bar"><i class="${s.prediction}" style="--w:${s.high_risk_percent}%"></i></span>
    </button></li>`;
  }).join('') || '<li class="empty-watch">No ratings available for this day.</li>';
}

function renderHero() {
  const b = state.board, rated = b.stocks.filter((s) => s.prediction);
  const count = (k) => rated.filter((s) => s.prediction === k).length;
  const hi = count('High'), me = count('Medium'), lo = count('Low');
  $('n-high').textContent = hi; $('n-medium').textContent = me; $('n-low').textContent = lo;
  const isLatest = b.date === state.latest;
  $('asof').textContent = (isLatest ? 'Latest data · ' : 'Past day · ') + prettyDate(b.date);
  const unrated = b.stocks.length - rated.length;
  $('unrated').hidden = !unrated;
  const names = b.stocks.filter((s) => !s.prediction).map((s) => s.ticker).join(', ');
  $('unrated').textContent = unrated
    ? `${names} can’t be rated right now: its price made an unusually big one-day jump recently (possibly a dividend or share split), so its recent history isn’t reliable enough yet.` : '';
  $('headline').textContent = !rated.length ? 'No ratings available for this day'
    : hi === 0 ? (isLatest ? 'All quiet: no stocks look risky right now' : 'No stocks looked risky on this day')
      : `${hi} of ${rated.length} rated stocks ${isLatest ? (hi === 1 ? 'looks' : 'look') : 'looked'} risky ${isLatest ? 'right now' : 'on this day'}`;
  const m = $('meter').children, tot = rated.length || 1;
  m[0].style.flexGrow = hi / tot; m[1].style.flexGrow = me / tot; m[2].style.flexGrow = lo / tot;
  document.querySelectorAll('.chip').forEach((c) => {
    const k = c.dataset.filter, label = { All: 'All', High: 'High risk', Medium: 'Medium', Low: 'Low risk' }[k];
    c.textContent = k === 'All' ? `All (${b.stocks.length})` : `${label} (${count(k)})`;
  });
}

function visibleStocks() {
  const q = state.query.trim().toLowerCase();
  let list = state.board.stocks.filter((s) => {
    if (state.filter !== 'All' && s.prediction !== state.filter) return false;
    if (!q) return true;
    const [name, sector] = COMPANIES[s.ticker] || ['', ''];
    return (s.ticker + ' ' + name + ' ' + sector).toLowerCase().includes(q);
  });
  const risk = (s) => (s.prediction ? s.high_risk_percent : -1);
  const sorters = {
    risk: (a, b) => risk(b) - risk(a),
    calm: (a, b) => (a.prediction ? risk(a) : 999) - (b.prediction ? risk(b) : 999),
    move: (a, b) => Math.abs(b.change_1d_pct ?? 0) - Math.abs(a.change_1d_pct ?? 0),
    az: (a, b) => a.ticker.localeCompare(b.ticker),
  };
  return list.sort(sorters[state.sort]);
}

function renderGrid() {
  const list = visibleStocks();
  $('empty').hidden = list.length > 0;
  $('grid').innerHTML = list.map((s, i) => {
    const [name, sector] = COMPANIES[s.ticker] || [s.ticker, ''];
    const k = s.prediction || 'None';
    const color = css(k === 'High' ? '--high' : k === 'Medium' ? '--medium' : k === 'Low' ? '--low' : '--muted');
    const mid = s.prediction
      ? `<div><div class="big num">${s.high_risk_percent.toFixed(0)}<small>%</small></div><div class="big-cap">chance of a drop of 5% or more</div></div>${sparkline(s.spark, color)}`
      : `<p class="msg">${esc(s.message)}</p>`;
    return `<button class="card ${k === 'None' ? 'nodata' : k}" style="--i:${i}" data-ticker="${s.ticker}"
        aria-label="${esc(name)} (${s.ticker}): ${s.prediction ? RISK[s.prediction].label + ', ' + s.high_risk_percent.toFixed(0) + '% chance of a big drop' : 'no rating'}. Open details.">
      <div class="card-top"><div><div class="tk">${s.ticker}</div><div class="co">${esc(name)}</div></div>
        <span class="pill ${k}">${s.prediction ? RISK[s.prediction].label : 'No rating'}</span></div>
      <div class="card-mid">${mid}</div>
      <div class="card-bot"><span class="price num">${money(s.close)}</span>${chg(s.change_1d_pct)}</div>
    </button>`;
  }).join('');
}

/* ---------- detail drawer ---------- */
function openDetail(ticker) {
  const s = state.board.stocks.find((x) => x.ticker === ticker);
  if (!s) return;
  state.selected = ticker;
  const [name, sector] = COMPANIES[ticker] || [ticker, ''];
  renderDetail(s, name, sector);               // instant: everything the overview already knows
  $('backdrop').hidden = false; $('drawer').hidden = false; $('drawer').scrollTop = 0;
  document.body.style.overflow = 'hidden'; $('close').focus();

  const cached = state.history[ticker];
  (cached ? Promise.resolve(cached)
    : getJSON(`/api/history?ticker=${ticker}`).then((h) => (state.history[ticker] = h.rows)).catch(() => null))
    .then((h) => { if (state.selected === ticker) drawChart(h); });
  if (s.prediction) {                          // slower: "what stood out" needs the server
    getJSON(`/api/predict?ticker=${ticker}&date=${state.board.date}`).catch(() => null)
      .then((b) => { if (state.selected === ticker) fillClues(b); });
  }
}

function renderDetail(s, name, sector) {
  let html = `<div class="d-head"><div><h2 id="d-title">${s.ticker}</h2>
      <p class="d-sub">${esc(name)}${sector ? ' · ' + sector : ''}</p>
      <div class="d-price"><span class="num">${money(s.close)}</span>${chg(s.change_1d_pct)}</div></div>
      <button class="close" id="close" aria-label="Close details">×</button></div>`;
  if (s.prediction) {
    const c = s.prediction, p = s.high_risk_percent, [vt, vp] = verdict({ predicted_class: c, high_risk_percent: p });
    const col = css(c === 'High' ? '--high' : c === 'Medium' ? '--medium' : '--low');
    const R = 54, C = 2 * Math.PI * R;
    const bars = [['Low', 'Small dip or none (under 2%)'], ['Medium', 'Moderate dip (2–5%)'], ['High', 'Big drop (5% or more)']]
      .map(([k, lab]) => `<div class="bar-row"><span>${lab}</span><span class="pct num">${(s.probabilities[k] * 100).toFixed(0)}%</span>
        <div class="bar-track"><div class="bar-fill ${k}" data-w="${(s.probabilities[k] * 100).toFixed(1)}"></div></div></div>`).join('');
    html += `<div class="panel verdict">
        <div class="ring" role="img" aria-label="${p.toFixed(0)} percent chance of a drop of 5 percent or more">
          <svg viewBox="0 0 128 128" width="128" height="128"><circle class="track" cx="64" cy="64" r="${R}" fill="none" stroke-width="12"/>
          <circle class="arc" id="arc" cx="64" cy="64" r="${R}" fill="none" stroke="${col}" stroke-width="12" stroke-linecap="round"
            stroke-dasharray="${C}" stroke-dashoffset="${C}" data-offset="${C * (1 - p / 100)}"/></svg>
          <div class="ring-c"><b class="num">${p.toFixed(0)}%</b><span>chance of a<br>5%+ drop</span></div></div>
        <div class="v-text"><span class="pill ${c}">${RISK[c].label}</span><h3 style="margin-top:8px">${vt}</h3><p>${vp}</p></div></div>
      <div class="panel"><h3>What could happen in the next 5 trading days</h3><p class="sub">How likely each outcome is, based on how similar situations played out before.</p>
        <div class="bars">${bars}</div>
        <p class="ref">For reference: in the past, roughly 1 in 5 days was followed by a drop this big.</p></div>
      <div class="panel" id="clues-panel"><h3>What stood out</h3><p class="sub">Things that look different from normal right now. They’re clues, not proof.</p>
        <ul class="clues" id="clues"><li class="clue"><div><small>Looking for clues…</small></div></li></ul></div>`;
  } else {
    html += `<div class="panel"><h3>No rating for this stock</h3><p class="sub" style="margin:0">${esc(s.message || '')}</p></div>`;
  }
  html += `<div class="panel"><h3>Price history</h3>
      <div class="range" id="range">${[['1M', 21], ['3M', 63], ['6M', 126], ['1Y', 252], ['All', 0]]
        .map(([l, n]) => `<button type="button" data-n="${n}" class="${n === state.range ? 'on' : ''}">${l}</button>`).join('')}</div>
      <div id="chart"><p class="sub">Loading chart…</p></div></div>
    <p class="fine-d">Educational tool, not financial advice. Ratings are estimates and can be wrong.</p>`;
  $('drawer-body').innerHTML = html;
  requestAnimationFrame(() => requestAnimationFrame(() => {
    const arc = $('arc'); if (arc) arc.style.strokeDashoffset = arc.dataset.offset;
    document.querySelectorAll('.bar-fill').forEach((b) => (b.style.width = b.dataset.w + '%'));
  }));
  if (state.history[s.ticker]) drawChart(state.history[s.ticker]);
}

function fillClues(body) {
  const panel = $('clues-panel'); if (!panel) return;
  const feats = (body && body.top_features || []).slice(0, 4);
  if (!feats.length) { panel.hidden = true; return; }
  $('clues').innerHTML = feats.map((f) => {
    const d = describeClue(f);
    return `<li class="clue"><span class="clue-ic" aria-hidden="true">${d.icon}</span><div><b>${esc(d.text)}</b></div></li>`;
  }).join('');
}

function drawChart(hist) {
  const el = $('chart');
  if (!el) return;
  if (!hist || !window.Plotly) { el.innerHTML = '<p class="sub">The price chart isn’t available right now.</p>'; return; }
  const upto = hist.filter((r) => r.date <= state.board.date);
  const rows = state.range ? upto.slice(-state.range) : upto;
  const x = rows.map((r) => r.date), y = rows.map((r) => r.close);
  const accent = css('--accent'), muted = css('--muted'), line = css('--line');
  const traces = [
    { x, y, type: 'scatter', mode: 'lines', name: 'Price', line: { color: accent, width: 2.4, shape: 'spline', smoothing: 0.3 },
      fill: 'tozeroy', fillcolor: accent + '1f', hovertemplate: '%{x|%d %b %Y}<br><b>Rs %{y:,.2f}</b><extra></extra>' },
    { x, y: rows.map((r) => r.sma20), type: 'scatter', mode: 'lines', name: '20-day average',
      line: { color: muted, width: 1.5, dash: 'dot' }, hovertemplate: '20-day average: Rs %{y:,.2f}<extra></extra>' },
    { x: [x[x.length - 1]], y: [y[y.length - 1]], type: 'scatter', mode: 'markers', hoverinfo: 'skip', showlegend: false,
      marker: { color: accent, size: 9, line: { color: css('--card'), width: 2 } } },
  ];
  const lo = Math.min(...y.filter((v) => v != null)), hi = Math.max(...y.filter((v) => v != null)), pad = (hi - lo) * 0.12 || 1;
  Plotly.react(el, traces, {
    margin: { l: 46, r: 8, t: 6, b: 28 }, height: 280, paper_bgcolor: 'rgba(0,0,0,0)', plot_bgcolor: 'rgba(0,0,0,0)',
    font: { color: muted, size: 12 }, showlegend: true, legend: { orientation: 'h', y: 1.12, x: 0, font: { size: 11 } },
    xaxis: { showgrid: false, linecolor: line, tickformat: '%b %Y', fixedrange: true },
    yaxis: { gridcolor: line, zeroline: false, range: [lo - pad, hi + pad], tickprefix: '', fixedrange: true },
    hovermode: 'x unified',
  }, { displayModeBar: false, responsive: true });
}

function closeDetail() {
  state.selected = null;
  $('drawer').hidden = true; $('backdrop').hidden = true; document.body.style.overflow = '';
}

/* ---------- wiring ---------- */
function setFilter(f) {
  state.filter = state.filter === f && f !== 'All' ? 'All' : f;
  document.querySelectorAll('.chip').forEach((c) => c.classList.toggle('active', c.dataset.filter === state.filter));
  if (state.board) renderGrid();
}

function wire() {
  $('chips').addEventListener('click', (e) => { const b = e.target.closest('.chip'); if (b) setFilter(b.dataset.filter); });
  $('summary').addEventListener('click', (e) => { const b = e.target.closest('.sum-tile'); if (b) { setFilter(b.dataset.filter); $('grid').scrollIntoView({ behavior: 'smooth', block: 'start' }); } });
  $('q').addEventListener('input', (e) => { state.query = e.target.value; if (state.board) renderGrid(); });
  $('sort').addEventListener('change', (e) => { state.sort = e.target.value; if (state.board) renderGrid(); });
  $('date').addEventListener('change', (e) => { if (e.target.value) loadBoard(e.target.value); });
  $('latest').addEventListener('click', () => loadBoard(null));
  const open = (e) => { const c = e.target.closest('.card, .watch-row'); if (c) openDetail(c.dataset.ticker); };
  $('grid').addEventListener('click', open);
  $('watch-list').addEventListener('click', open);
  $('backdrop').addEventListener('click', closeDetail);
  document.addEventListener('keydown', (e) => { if (e.key === 'Escape' && !$('drawer').hidden) closeDetail(); });
  $('drawer').addEventListener('click', (e) => {
    if (e.target.closest('#close')) closeDetail();
    const r = e.target.closest('#range button');
    if (r) {
      state.range = parseInt(r.dataset.n, 10);
      document.querySelectorAll('#range button').forEach((b) => b.classList.toggle('on', b === r));
      drawChart(state.history[state.selected]);
    }
  });
  $('theme').addEventListener('click', () => {
    const t = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
    document.documentElement.dataset.theme = t; localStorage.setItem('theme', t);
    if (state.board) renderGrid();
    if (state.selected) drawChart(state.history[state.selected]);
  });
}

/* gentle fade-in for the sections below the fold as they scroll into view */
function initReveal() {
  const els = document.querySelectorAll('.reveal');
  if (!('IntersectionObserver' in window)) { els.forEach((e) => e.classList.add('in')); return; }
  const io = new IntersectionObserver((entries) => entries.forEach((en) => {
    if (en.isIntersecting) { en.target.classList.add('in'); io.unobserve(en.target); }
  }), { threshold: 0.12, rootMargin: '0px 0px -40px 0px' });
  els.forEach((e, i) => { e.style.transitionDelay = (e.classList.contains('step') ? (i % 3) * 80 : 0) + 'ms'; io.observe(e); });
}

wire();
initReveal();
(async function init() {
  try {
    const t = await getJSON('/api/tickers');
    $('date').min = t.date_min; $('date').max = t.date_max;
  } catch (_) { /* board call below shows the friendly error */ }
  await loadBoard(null);
})();
