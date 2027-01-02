/* RDNA4 LLM Research — static SPA over data.json + docs/*.html + raw/* */
(() => {
  'use strict';
  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const app = $('#app');
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const fmt = (v, d = 1) => v == null || isNaN(v) ? '—' : Number(v).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
  const fmtInt = v => v == null ? '—' : Number(v).toLocaleString('en-US');
  const bytes = n => n < 1024 ? n + ' B' : n < 1048576 ? (n / 1024).toFixed(1) + ' KB' : (n / 1048576).toFixed(1) + ' MB';
  const ctxK = v => v == null ? '—' : (v >= 1024 ? Math.round(v / 1024) + 'K' : v);
  const store = {
    get(k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
    set(k, v) { try { localStorage.setItem(k, v); } catch (e) { /* private mode */ } },
  };
  const CORRECTED = '2026-11-05';

  let D = null;              // data.json
  const docCache = {};
  let searchIdx = null;
  const redraws = [];        // charts to re-render on resize

  // ------------------------------------------------------------------ helpers
  const docBySlug = s => D.docs.find(d => d.slug === s);
  const GH = '<svg viewBox="0 0 16 16" width="15" height="15" aria-hidden="true" style="vertical-align:-2px"><path fill="currentColor" d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z"/></svg>';
  const projects = () => D.meta.projects;
  const projById = id => projects().find(p => p.id === id);
  // longest matching prefix wins; the benchmarks repo has the empty prefix
  const projOf = path => [...projects()].sort((a, b) => b.prefix.length - a.prefix.length).find(p => path.startsWith(p.prefix));
  function ghFile(path, isDir) {
    const p = projOf(path); if (!p) return null;
    const rel = path.slice(p.prefix.length).replace(/\/$/, '');
    if (isDir) return `${p.url}/tree/${p.branch}/${rel}`;
    const f = D.files.find(x => x.p === path);
    return f?.g ? `${p.url}/blob/${p.branch}/${rel}` : null;
  }
  const fileHref = p => '/files/' + p;
  const shortModel = m => m.replace(/-v(\d)$/, ' v$1');

  function cqGroup(r) {
    const p = r.path;
    if (p.includes('/superseded/')) return 'superseded';
    if (p.includes('/fixed-prompts/')) return 'fixed prompts';
    if (p.includes('/strategies/')) return 'strategies';
    if (p.includes('/sweep/')) return 'sampling sweep';
    if (p.includes('/raw/')) return 'raw';
    return 'baseline';
  }
  // prompts were fixed in place on 2026-11-05 ~20:00; fixed-prompts/ holds the reruns
  const cqCorrected = r => r.path.includes('/fixed-prompts/') || (r.date && r.date >= '2026-11-06');
  const isBaseline = r => r.path === `benchmarks/${r.model}/code-quality.txt`;

  function family(m) {
    const l = m.toLowerCase();
    if (l.startsWith('qwen4')) return 'Qwen4 35B-A3B';
    if (l.startsWith('qwen3.8-flash')) return 'Qwen3.8 Flash-Next';
    if (l.startsWith('qwen3.8')) return 'Qwen3.8 27B';
    if (l.startsWith('qwen3.6')) return 'Qwen3.6 35B-A3B';
    if (l.startsWith('qwen3.5')) return 'Qwen3.5';
    if (l.startsWith('qwen3-next')) return 'Qwen3-Next 80B';
    if (l.startsWith('qwen3-coder')) return 'Qwen3-Coder-Next';
    if (l.startsWith('gemma')) return 'Gemma 4';
    if (l.startsWith('laguna')) return 'Laguna XS.2';
    if (l.startsWith('nemotron')) return 'Nemotron 3.5';
    return 'Other';
  }

  // ------------------------------------------------------------------ tooltip
  const tip = $('#tip');
  function showTip(e, html) {
    tip.innerHTML = html; tip.hidden = false;
    const r = tip.getBoundingClientRect();
    let x = e.clientX + 14, y = e.clientY + 14;
    if (x + r.width > innerWidth - 8) x = e.clientX - r.width - 14;
    if (y + r.height > innerHeight - 8) y = e.clientY - r.height - 14;
    tip.style.left = Math.max(8, x) + 'px'; tip.style.top = Math.max(8, y) + 'px';
  }
  const hideTip = () => { tip.hidden = true; };
  const tipRows = (title, rows) => `<b>${esc(title)}</b>` + rows.filter(r => r[1] != null && r[1] !== '').map(([k, v]) => `<div class="r"><span>${esc(k)}</span><span>${esc(v)}</span></div>`).join('');
  function bindTips(root, getter) {
    root.addEventListener('mousemove', e => { const t = e.target.closest('[data-tip]'); if (t) showTip(e, getter(t.dataset.tip)); else hideTip(); });
    root.addEventListener('mouseleave', hideTip);
  }

  // ------------------------------------------------------------------ charts
  /* Horizontal bar chart. rows: {label, value, href, tip(html), dim} */
  function hbar(el, rows, o = {}) {
    const draw = () => {
      const W = Math.max(280, el.clientWidth || 600);
      const rowH = o.rowH || 24, top = 6, bottom = 26;
      const labW = Math.min(o.labW || 210, W * 0.42);
      const valW = 64;
      const H = top + rows.length * rowH + bottom;
      const x0 = labW + 8, x1 = W - valW;
      const vals = rows.map(r => r.value).filter(v => v != null && v > 0);
      let sx, ticks;
      if (o.log) {
        const lo = Math.pow(10, Math.floor(Math.log10(Math.min(...vals)))), hi = Math.pow(10, Math.ceil(Math.log10(Math.max(...vals))));
        sx = v => x0 + (Math.log10(Math.max(v, lo)) - Math.log10(lo)) / (Math.log10(hi) - Math.log10(lo)) * (x1 - x0);
        ticks = []; for (let t = lo; t <= hi * 1.001; t *= 10) ticks.push(t);
      } else {
        const mx = o.max ?? Math.max(...vals) * 1.05;
        sx = v => x0 + (v / mx) * (x1 - x0);
        const step = o.step || niceStep(mx);
        ticks = []; for (let t = 0; t <= mx + 1e-9; t += step) ticks.push(t);
      }
      const tf = o.tickFmt || (v => o.log ? String(v) : fmtInt(v));
      let s = `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="${esc(o.title || 'bar chart')}">`;
      for (const t of ticks) { const x = sx(t); s += `<line class="gl" x1="${x}" x2="${x}" y1="${top}" y2="${H - bottom}"/><text class="tick" x="${x}" y="${H - 8}" text-anchor="middle">${tf(t)}</text>`; }
      rows.forEach((r, i) => {
        const y = top + i * rowH, bh = Math.min(14, rowH - 8), by = y + (rowH - bh) / 2;
        const w = r.value == null ? 0 : Math.max(2, sx(r.value) - x0 + (o.log ? 0 : 0));
        const lab = r.label.length > labW / 6.6 ? r.label.slice(0, Math.floor(labW / 6.6) - 1) + '…' : r.label;
        s += `<g class="row" data-tip="${i}" ${r.href ? `data-href="${esc(r.href)}"` : ''}>`;
        s += `<rect class="hit" x="0" y="${y}" width="${W}" height="${rowH}"/>`;
        s += `<text class="lbl" x="${labW}" y="${y + rowH / 2 + 4}" text-anchor="end">${esc(lab)}</text>`;
        if (r.value != null) s += `<path class="bar ${r.cls || ''} ${r.dim ? 'dim' : ''}" d="${roundBar(x0, by, w, bh)}"/>`;
        s += `<text class="val" x="${x0 + w + 6}" y="${y + rowH / 2 + 4}">${esc(r.text ?? (r.value == null ? '—' : fmt(r.value, o.dec ?? 1)))}</text></g>`;
      });
      s += `<line class="base" x1="${x0}" x2="${x0}" y1="${top}" y2="${H - bottom}"/></svg>`;
      el.innerHTML = s;
    };
    el.classList.add('chart');
    draw();
    redraws.push({ el, draw });
    if (!el._bound) {
      el._bound = true;
      bindTips(el, i => rows[i].tip || esc(rows[i].label));
      el.addEventListener('click', e => { const g = e.target.closest('[data-href]'); if (g) go(g.dataset.href); });
    }
  }
  function roundBar(x, y, w, h) { const r = Math.min(4, w / 2, h / 2); return `M${x},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + h - r}Q${x + w},${y + h} ${x + w - r},${y + h}H${x}Z`; }
  function niceStep(mx) { const raw = mx / 5, p = Math.pow(10, Math.floor(Math.log10(raw))); const n = raw / p; return (n < 1.5 ? 1 : n < 3 ? 2 : n < 7 ? 5 : 10) * p; }

  /* Dot strip: groups [{label, values:[{v, tip}]}], x 0..max */
  function dotStrip(el, groups, o = {}) {
    const draw = () => {
      const W = Math.max(280, el.clientWidth || 600), rowH = 30, top = 6, bottom = 26;
      const labW = Math.min(170, W * 0.36), x0 = labW + 10, x1 = W - 16, H = top + groups.length * rowH + bottom;
      const lo = o.min ?? 0, hi = o.max ?? 50, sx = v => x0 + (v - lo) / (hi - lo) * (x1 - x0);
      let s = `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="${esc(o.title || 'dot plot')}">`;
      for (let t = lo; t <= hi; t += o.step || 5) { const x = sx(t); s += `<line class="gl" x1="${x}" x2="${x}" y1="${top}" y2="${H - bottom}"/><text class="tick" x="${x}" y="${H - 8}" text-anchor="middle">${t}</text>`; }
      groups.forEach((g, i) => {
        const cy = top + i * rowH + rowH / 2;
        s += `<text class="lbl" x="${labW}" y="${cy + 4}" text-anchor="end">${esc(g.label)}</text>`;
        const m = g.values.reduce((a, b) => a + b.v, 0) / g.values.length;
        s += `<line class="meanl" x1="${sx(m)}" x2="${sx(m)}" y1="${cy - 9}" y2="${cy + 9}"/>`;
        const seen = {};
        g.values.forEach((d, j) => {
          const k = d.v; seen[k] = (seen[k] || 0) + 1; const off = (seen[k] - 1) * 5 * (seen[k] % 2 ? 1 : -1);
          s += `<circle class="dot" cx="${sx(d.v)}" cy="${cy + off}" r="5" data-tip="${i}:${j}" ${d.href ? `data-href="${esc(d.href)}"` : ''} style="cursor:pointer"/>`;
        });
      });
      el.innerHTML = s + '</svg>';
    };
    el.classList.add('chart'); draw(); redraws.push({ el, draw });
    if (!el._bound) {
      el._bound = true;
      bindTips(el, k => { const [i, j] = k.split(':').map(Number); return groups[i].values[j].tip; });
      el.addEventListener('click', e => { const g = e.target.closest('[data-href]'); if (g) go(g.dataset.href); });
    }
  }
  let rT; addEventListener('resize', () => { clearTimeout(rT); rT = setTimeout(() => { for (const r of redraws) if (r.el.isConnected) r.draw(); }, 120); });

  // ------------------------------------------------------------------ pictures and video (benchmarks/picture-test)
  const PIC_SETS = [['screens', 'screenshots'], ['charts', 'charts made for this'], ['chartqa', 'charts from the web'], ['docvqa', 'scanned documents'], ['textvqa', 'text in photos'], ['realworldqa', 'photos of places and things']];
  const CLIP_SETS = [['screen', 'screen recording'], ['shapes', 'moving shapes'], ['coast', 'driving game']];
  /* the plain runs (thinking off, no extra settings) with totals; min = the smallest letter size at which, and at every size above it, at least two of the three codes are read right */
  function picRows(effort = 'none') {
    const small = l => { let m = null; for (const [px, ok, n] of l || []) { if (ok < 2 / 3 * n) break; m = px; } return m ?? 40; };
    return (D.m.pictures || []).filter(r => r.effort === effort && !r.tag).map(r => ({ ...r, ok: Object.values(r.sets).reduce((a, s) => a + s[0], 0), n: Object.values(r.sets).reduce((a, s) => a + s[1], 0), min: { hd: small(r.letters.hd), k4: small(r.letters['4k']) } }));
  }
  const px = v => v > 32 ? 'not even 32 px' : v + ' px';
  const picTip = r => tipRows(r.label, [['all questions', `${r.ok} of ${r.n}`], ...PIC_SETS.filter(([k]) => r.sets[k]).map(([k, t]) => [t, r.sets[k].join(' of ')]), ['smallest letters, full HD', px(r.min.hd)], ['smallest letters, 4K', px(r.min.k4)], ...Object.entries(r.first || {}).filter(([k]) => k === 'editor' || k === 'desktop4k').map(([k, v]) => [`first token, ${k === 'editor' ? '1600 x 1000' : '4K'} picture`, `${fmt(v[0], 2)} s (${fmtInt(v[1])} tokens)`])]);

  // ------------------------------------------------------------------ derived data
  function models() {
    const M = {};
    const get = m => M[m] ??= { model: m, family: family(m), code: [], tput: null, kld: {}, cdn: null, tools: null, fit: null };
    for (const r of D.m.code) if (r.folder !== 'raw') get(r.model).code.push(r);
    for (const r of D.m.throughput) if (r.folder !== 'raw') { const m = get(r.model); if (!m.tput || (r.file === 'throughput.txt' && !m.tput.served)) m.tput = r; }
    for (const r of D.m.kld) if (r.folder !== 'raw') get(r.model).kld[r.ref] = r;
    for (const r of D.m.cdn) get(r.model).cdn = r;
    for (const r of D.m.tools) get(r.model).tools = r;
    for (const r of D.m.fit) get(r.model).fit = r;
    for (const r of D.m.depthsweep || []) get(r.model).depth = r;
    for (const m of Object.values(M)) {
      m.base = m.code.find(isBaseline) || null;
      m.best = m.code.reduce((a, b) => (!a || b.pass / b.total > a.pass / a.total) && b.total === 50 ? b : a, null);
      m.kldv = m.kld.bf16 || m.kld.q8_0 || null;
      const sd = m.code.filter(r => r.path.includes('/seeds/') && r.total === 50).map(r => r.pass);
      const mu = sd.reduce((x, v) => x + v, 0) / (sd.length || 1);
      m.seeds = sd.length > 1 ? { n: sd.length, mean: mu, sd: Math.sqrt(sd.reduce((x, v) => x + (v - mu) ** 2, 0) / (sd.length - 1)) } : null;
    }
    return Object.values(M).sort((a, b) => a.model.localeCompare(b.model));
  }

  // ------------------------------------------------------------------ router
  // Keep in sync with the route regex in deploy.sh: nginx serves the app only under these prefixes.
  const ROUTE_KINDS = ['doc', 'models', 'model', 'code', 'kld', 'strata', 'projects', 'densemoe', 'strata-oss', 'photon', 'arc', 'pagoda', 'boids', 'coast-road', 'lanka-village', 'airport', 'warrior', 'characters', 'agent', 'files'];
  const ROUTE_RE = new RegExp(`^/(?:$|(?:${ROUTE_KINDS.join('|')})(?:/|$))`);
  function go(p) {
    if (p !== location.pathname + location.search) history.pushState(null, '', p);
    if (!p.startsWith('/doc/')) scrollTo(0, 0);   // doc() scrolls to its own anchor
    route();
  }
  function setHead(canonical, indexable) {
    canon = canonical;
    let c = $('link[rel=canonical]');
    if (!c) { c = document.createElement('link'); c.rel = 'canonical'; document.head.append(c); }
    c.href = 'https://covfefe.au' + encodeURI(canonical);   // not location.origin: the raw IP serves the same pages
    let r = $('meta[name=robots]');
    if (!indexable && !r) { r = document.createElement('meta'); r.name = 'robots'; document.head.append(r); }
    if (r) r.content = indexable ? 'index,follow' : 'noindex';
  }
  document.addEventListener('click', e => {
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    const a = e.target.closest('a[href]');
    if (!a || (a.target && a.target !== '_self') || a.hasAttribute('download')) return;
    const u = new URL(a.href, location.href);
    if (u.origin !== location.origin || !ROUTE_RE.test(u.pathname)) return;
    e.preventDefault();
    go(u.pathname + u.search);
  });
  async function route() {
    hideTip();
    $('#mainnav').classList.remove('open');
    const h = decodeURIComponent(location.pathname || '/');
    const [, kind, ...rest] = h.split('/');
    const known = !kind || ROUTE_KINDS.includes(kind);
    setHead(kind === 'doc' ? '/doc/' + (rest[0] || 'readme') : h, known && kind !== 'files');   // nginx sends noindex for /files/ too
    $$('#mainnav > a').forEach(a => a.classList.toggle('on', a.dataset.r === (kind || '')));
    if (kind !== 'doc') $('#sidedocs').innerHTML = '';
    const prevKind = app.dataset.kind;
    app.dataset.kind = kind || 'home';
    redraws.length = 0;
    try {
      if (!kind) return home();
      if (kind === 'doc') return doc(rest[0] || 'readme', rest.slice(1).join('/'), prevKind === 'doc');
      if (kind === 'models') return modelsPage();
      if (kind === 'model') return modelPage(rest.join('/'));
      if (kind === 'code') return codePage(rest.join('/'));
      if (kind === 'kld') return kldPage(rest[0]);
      if (kind === 'strata') return strataPage();
      if (kind === 'projects') return projectsPage();
      if (kind === 'densemoe') return denseMoePage();
      if (kind === 'strata-oss') return strataOssPage();
      if (kind === 'photon') return photonPage();
      if (kind === 'arc') return arcPage();
      if (kind === 'pagoda') return pagodaPage();
      if (kind === 'boids') return boidsPage();
      if (kind === 'coast-road') return coastRoadPage();
      if (kind === 'lanka-village') return villagePage();
      if (kind === 'airport') return airportPage();
      if (kind === 'warrior') return warriorPage();
      if (kind === 'characters') return charactersPage(rest[0]);
      if (kind === 'agent') return agentPage();
      if (kind === 'files') return filesPage(rest.join('/'), prevKind === 'files');
      app.innerHTML = `<div class="wrap"><div class="empty">Not found. <a href="/">Back to overview</a></div></div>`;
    } catch (err) {
      console.error(err);
      app.innerHTML = `<div class="wrap"><div class="note">Something went wrong rendering this page: ${esc(err.message)}</div></div>`;
    }
  }
  let canon = '/';
  // build.py's titles (with headline numbers on model pages) win, so a page keeps the title it was indexed under
  function setTitle(t) { document.title = D.titles?.[canon] || (t ? `${t} · RDNA4 LLM Research` : 'RDNA4 LLM Research'); }
  const footer = () => `<div class="footer"><span>Built ${esc(D.meta.built.slice(0, 16).replace('T', ' '))} UTC from ${projects().map(p => `<a href="${p.url}" target="_blank" rel="noopener">${esc(p.name)}</a>@<a class="mono" href="${p.url}/commit/${p.commit}" target="_blank" rel="noopener">${esc(p.commit)}</a>`).join(' · ')}</span><span>Every figure measured on the RDNA4 box unless the page says otherwise (the Arc B580 page is a second machine); raw evidence under <a href="/files/benchmarks/">benchmarks/</a>.</span></div>`;

  // ------------------------------------------------------------------ overview
  async function home() {
    setTitle('');
    const M = models();
    const readme = docBySlug('readme');
    const totalWords = D.docs.reduce((a, d) => a + d.words, 0);
    const cqFiles = D.m.code.filter(r => r.folder !== 'raw').length;
    const bestTg = D.m.throughput.reduce((a, b) => b.tg > (a?.tg || 0) ? b : a, null);
    const bestCq = D.m.code.filter(r => r.total === 50).reduce((a, b) => b.pass > (a?.pass || 0) ? b : a, null);
    const bestKld = D.m.kld.filter(r => r.kld > 0 && r.ref === 'bf16').reduce((a, b) => !a || b.kld < a.kld ? b : a, null);

    app.innerHTML = `<div class="wrap">
      <section class="hero">
        <div>
          <div class="eyebrow">Measured, not assumed · ${projects().length} open repositories</div>
          <h1>Local LLMs on AMD RDNA4, benchmarked end to end</h1>
          <p class="lede">Throughput, VRAM fit, GGUF quantization fidelity against BF16, speculative decoding, long-context recall at real depth, executed code quality and tool calling — for every model that ran on this machine under llama.cpp + ROCm. Conclusions link straight to the raw logs they were drawn from.</p>
        </div>
        <div class="hw"><dl>
          <dt>GPUs</dt><dd>RX 9070 XT 16 GB + Radeon AI PRO R9700 32 GB</dd>
          <dt>Architecture</dt><dd>RDNA4 / gfx1201, PCIe 5.0 x8 each</dd>
          <dt>Host</dt><dd>Ryzen 7 9800X3D, 128 GB DDR5-4800 (32 GB DDR5-6000 before 2026-12-18)</dd>
          <dt>Stack</dt><dd>CachyOS, ROCm 10.2, llama.cpp router build (upstream + local fixes)</dd>
        </dl></div>
      </section>
      <div class="tiles">
        <div class="tile"><div class="v">${bestTg ? fmt(bestTg.tg, 0) : '—'}<small>tok/s</small></div><div class="k">Fastest generation probe</div><div class="s">${esc(bestTg?.model || '')}</div></div>
        <div class="tile"><div class="v">${bestCq ? bestCq.pass : '—'}<small>/ 50</small></div><div class="k">Best code-quality run</div><div class="s">${esc(bestCq ? bestCq.model + ' · ' + bestCq.label : '')}</div></div>
        <div class="tile"><div class="v">${bestKld ? bestKld.kld.toFixed(4) : '—'}</div><div class="k">Lowest KLD vs BF16</div><div class="s">${esc(bestKld?.model || '')}</div></div>
        <div class="tile"><div class="v">${M.length}</div><div class="k">Model builds probed</div><div class="s">${cqFiles} code-quality runs scored</div></div>
        <div class="tile"><div class="v">${D.docs.length}</div><div class="k">Research write-ups</div><div class="s">${fmtInt(Math.round(totalWords / 1000))}K words</div></div>
        <div class="tile"><div class="v">${fmtInt(D.files.length)}</div><div class="k">Raw evidence files</div><div class="s">logs, answers, scripts</div></div>
      </div>

      ${D.m.characters && (D.m.demos || []).some(d => d.id === 'characters') ? `<a class="feature" href="/characters"><img src="/media/characters/poster.jpg" alt="Four 3D characters: a masked warrior, a viking, a desert traveller and a hunter" loading="lazy"><div><div class="eyebrow">New · 3D</div><h3>One picture in, a 3D character out, with a local Qwen4 deciding</h3><p>A viking, a traveller and a hunter you can turn around, with a cloak that swings in the wind. TRELLIS.2 makes the shape, Qwen4 finds the joints and names the parts, and it all takes about 10 minutes on this PC.</p></div></a>` : ''}
      ${(D.m.demos || []).some(d => d.id === 'warrior') ? `<a class="feature" href="/warrior"><img src="/media/warrior/poster.jpg" alt="A masked warrior in 3D with a cobra crown, holding a curved sword" loading="lazy"><div><div class="eyebrow">3D</div><h3>From one painting to a 3D warrior you can turn around</h3><p>Spin it and the skirt and hair swing out, press Wind, or zoom in on the mask. A first figure from TRELLIS.2 on the R9700, then a proper body with a skeleton, and the costume rebuilt piece by piece in Blender.</p></div></a>` : ''}
      ${(D.m.videogen || []).length ? `<a class="feature" href="/doc/video-gen"><img src="/raw/benchmarks/video-gen/clips/chase-768p-fast.jpg" alt="Still from an AI-made clip: a man leaps between rooftops at dusk" loading="lazy"><div><div class="eyebrow">New · video generation</div><h3>Making video at home: a 5-second clip with sound in 1 to 3 minutes on one Radeon R9700</h3><p>MiniMax H3 in ComfyUI: a minute for a clip at 480p, just over three at 768p, with speech that says the right words. Watch all 11 AI-made clips, and see how long each took.</p></div></a>` : ''}
      ${(D.m.demos || []).some(d => d.id === 'airport') ? `<a class="feature" href="/airport"><img src="/raw/benchmarks/pi-airport-diorama/shots/apron-sunset.jpg" alt="" loading="lazy"><div><div class="eyebrow">New · demo</div><h3>Qwen4-35B-A3B built a miniature airport on a floating island, unattended, in 7 hours</h3><p>Skyharbour International: two runways, a 16-gate terminal, 24 aircraft landing, taking off and taxiing, 133 ground vehicles, and a cutaway side with a baggage tunnel and an underground station, at sunset with a daylight toggle. The Pi coding agent and Qwen4 built it in Three.js from a written brief: 20 tasks, 11 acceptance checks, no human review. Run it in your browser.</p></div></a>` : ''}
      ${(D.m.demos || []).some(d => d.id === 'lanka-village') ? `<a class="feature" href="/lanka-village"><img src="/raw/benchmarks/pi-lanka-village/shots/temple.jpg" alt="" loading="lazy"><div><div class="eyebrow">Demo</div><h3>Qwen4-35B-A3B built a Sri Lankan village, tank and dagoba, unattended, in 5.3 hours</h3><p>Wewai dagabai, gamai pansalai: the tank, the dagoba, the village and the temple. The Pi coding agent and Qwen4 built the whole dry-zone scene in Three.js from a written brief: 18 tasks, 11 acceptance checks, no human review. Run it in your browser.</p></div></a>` : ''}
      ${(D.m.demos || []).some(d => d.id === 'coast-road') ? `<a class="feature" href="/coast-road"><img src="/raw/benchmarks/pi-coast-road/shots/night-lighthouse.jpg" alt="" loading="lazy"><div><div class="eyebrow">Demo</div><h3>Qwen4-35B-A3B built a drive to a lighthouse, unattended, in 4.9 hours</h3><p>The Pi coding agent and the new Qwen4 MoE: procedural hills, 5,825 trees, a 3.5 km road the car drives by itself, a lighthouse beam at night. 16 tasks, 11 acceptance checks, no human review. Run it in your browser.</p></div></a>` : ''}
      ${(D.m.demos || []).some(d => d.id === 'boids') ? `<a class="feature" href="/boids"><img src="/raw/benchmarks/pi-bonsai-boids/shots/obstacle.png" alt="" loading="lazy"><div><div class="eyebrow">Demo</div><h3>A 2-bit ternary 27B built a boids simulation, unattended, in 2.6 hours</h3><p>Ternary-Bonsai-2.5-27B and the Pi coding agent: a Web Worker flocking sim with a spatial grid, 10 tasks, no human review. Unlike the pagoda run it could see, and it reviewed its own screenshots.</p></div></a>` : ''}
      ${(D.m.demos || []).some(d => d.id === 'pagoda') ? `<a class="feature" href="/pagoda"><img src="/raw/benchmarks/pi-pagoda/shots/pagoda.jpg" alt="" loading="lazy"><div><div class="eyebrow">Demo</div><h3>Qwen3.8-27B built a 3D pagoda garden, unattended, in 12 hours</h3><p>The Pi coding agent on this machine's router, 16 tasks, 21 sessions, no human review. Run the scene in your browser, and see what a model that can't look at its own screenshots gets wrong.</p></div></a>` : ''}
      <div class="section-h"><h2>Research projects</h2><a href="/projects">All projects →</a></div>
      ${projectCards()}

      <div class="section-h"><h2>Headline results</h2><a id="headline-link" href="/doc/readme">Read in context →</a></div>
      <div class="headline" id="headline"><div class="loading">Loading…</div></div>

      <div class="section-h"><h2>The numbers</h2><a href="/models">All models →</a></div>
      <div class="grid2">
        <div class="card"><h3>Generation speed</h3><p class="sub">700-token code prompt, temperature 0, mean of 3 runs (tok/s). Single-card probe unless the file says otherwise; the Radiance runs are the router's, on both cards.</p><div class="legend"><span><i style="background:var(--s1)"></i>llama.cpp, 700-token probe</span><span><i style="background:var(--s3)"></i>Radiance, 700-token probe</span><span><i style="background:var(--s2)"></i>Strata engine, its own 6-prompt sweep</span></div><div id="c-tg"></div><div class="foot">Faded: partial CPU offload. Hover for setup and MTP draft acceptance; click for the model.</div></div>
        <div class="card"><h3>Code quality, baseline run</h3><p class="sub">Checks passed out of 50: the model reimplements 7 stdlib functions, scored by differential execution.</p><div id="c-cq"></div><div class="foot">Faded bars ran on the prompts before the ${CORRECTED} fix and can be up to 2 checks low.</div></div>
        <div class="card"><h3>Quantization fidelity: Qwen3.8-27B</h3><p class="sub">Mean KL divergence against the BF16 reference on wiki.test (log scale, lower is better).</p><div id="c-kld"></div><div class="foot"><a href="/kld">KLD tables and the Q8_0-reference runs →</a></div></div>
        <div class="card"><h3>Sampling is noise: Qwen3.8-27B Q8_0</h3><p class="sub">Code-quality score per run at each sampler setting (dots), mean (tick). Temp 0 repeats exactly.</p><div id="c-sweep"></div><div class="foot"><a href="/code">Every run, every task →</a></div></div>
        ${picRows().length ? `<div class="card"><h3>Questions about pictures</h3><p class="sub">Share of ${picRows()[0].n} questions answered right with thinking off: screenshots, charts, scanned documents and photos. Hover for each kind.</p><div id="c-pic"></div><div class="foot">Glimmer, Inkling and Mistral can't switch thinking off and think briefly. <a href="/doc/picture-test">How it was tested, kind by kind →</a></div></div>
        <div class="card"><h3>Smallest letters read on a 4K screenshot</h3><p class="sub">Codes of eight letters and digits, three at each of eight sizes from 32 to 8 pixels: the smallest font size at which a model still gets two of three right. Shorter is better.</p><div id="c-let"></div><div class="foot">Models shrink a 4K picture before they read it. On a full HD one ${(b => b.length ? `all but ${b.map(r => `${r.label} (${px(r.min.hd)})`).join(' and ')}` : 'all of them')(picRows().filter(r => r.min.hd > 8))} read 8-pixel letters.</div></div>` : ''}
        ${(D.m.videogen || []).length ? `<div class="card"><h3>Making a video clip</h3><p class="sub">Minutes to make one clip with sound: MiniMax H3 at 8 bits in ComfyUI, on the R9700 alone. Mean over the scenes; shorter is better.</p><div id="c-vid"></div><div class="foot">8 steps uses a speed-up add-on, 20 is the model as released. <a href="/doc/video-gen">How it was run, and how good the clips are →</a></div></div>` : ''}
      </div>

      <div class="section-h"><h2>Findings in the main write-up</h2><a href="/doc/readme">Open README →</a></div>
      <div class="doccards">${readme.toc.filter(t => t.level === 2).map(t => `<a class="doccard" href="/doc/readme/${esc(t.id)}"><b>${esc(t.title)}</b><span>README §</span></a>`).join('')}</div>

      ${projects().map(p => `<div class="section-h"><h2>${esc(p.title)}: write-ups</h2><a href="${p.url}" target="_blank" rel="noopener">${GH} ${esc(p.repo)}</a></div>
      <div class="doccards">${D.docs.filter(d => d.project === p.id).map(d => `<a class="doccard" href="/doc/${d.slug}"><b>${esc(d.title)}</b><span>${esc(d.path)} · ${Math.max(1, Math.round(d.words / 230))} min read</span></a>`).join('')}</div>`).join('')}
      ${footer()}</div>`;

    // charts
    const servedNow = new Set(D.m.throughput.filter(r => r.served).map(r => r.model));
    const tput = [...D.m.throughput].filter(r => r.folder !== 'raw' && (r.file === 'throughput.txt' || r.engine) && (r.served || !servedNow.has(r.model))).sort((a, b) => b.tg - a.tg);
    hbar($('#c-tg'), tput.map(r => ({
      label: shortModel(r.label || r.model), value: r.tg, href: '/model/' + r.model, dim: !!r.note, cls: r.engine === 'radiance' ? COLCLS[2] : r.engine ? 'alt' : '',
      tip: tipRows(r.label || r.model, [['engine', r.engine === 'radiance' ? 'Radiance' : r.engine ? 'Strata' : 'llama.cpp'], ['probe', r.probe], ['note', r.note], ['generation', fmt(r.tg, 1) + ' tok/s'], ['prefill', r.pp ? fmt(r.pp, 0) + ' tok/s' : null], ['MTP draft accept', r.draft ? r.draft + '%' : null], ['VRAM', r.vram ? fmtInt(r.vram) + ' MiB' : null], ['ctx', r.ctx], ['flags', r.flags], ['build', r.build], ['date', r.date.slice(0, 10)]]),
    })), { title: 'generation tok/s', dec: 1 });
    const base = M.filter(m => m.base).map(m => m.base).sort((a, b) => b.pass - a.pass);
    hbar($('#c-cq'), base.map(r => ({
      label: shortModel(r.model), value: r.pass, text: `${r.pass}/50`, href: '/model/' + r.model, dim: !cqCorrected(r),
      tip: tipRows(r.model, [['score', `${r.pass}/${r.total}`], ['tasks fully clean', `${r.clean}/${r.ntasks}`], ['prompts', cqCorrected(r) ? 'corrected' : 'old (≤2 low)'], ...r.tasks.map(t => [t.task, `${t.pass}/${t.total}`]), ['date', r.date.slice(0, 10)]]),
    })), { max: 50, step: 10, title: 'code quality' });
    const k = D.m.kld.filter(r => r.ref === 'bf16' && r.kld > 0 && r.model.startsWith('qwen3.8-27B')).sort((a, b) => a.kld - b.kld);
    hbar($('#c-kld'), k.map(r => ({
      label: r.model.replace('qwen3.8-27B-', ''), value: r.kld, text: r.kld.toFixed(4), href: fileHref(r.path),
      tip: tipRows(r.model, [['mean KLD', r.kld.toFixed(6)], ['99th pct KLD', r.kld99], ['same top token', r.same_top + '%'], ['PPL ratio', r.ppl_ratio], ['RMS Δp', r.rms_dp + '%']]),
    })), { log: true, title: 'KLD', tickFmt: v => String(v) });
    const sw = D.m.code.filter(r => r.model === 'qwen3.8-27B-Q8_0' && (r.path.includes('/sweep/') || r.path.includes('/minp/')) && r.total === 50);
    const groups = {};
    for (const r of sw) { const g = r.label.replace(/-run\d+$/, '').replace(/-repeat$/, ' repeat'); (groups[g] ??= []).push(r); }
    dotStrip($('#c-sweep'), Object.entries(groups).sort((a, b) => a[0].localeCompare(b[0], undefined, { numeric: true })).map(([g, rs]) => ({
      label: g, values: rs.map(r => ({ v: r.pass, href: fileHref(r.path), tip: tipRows(r.label, [['score', `${r.pass}/50`], ['clean tasks', `${r.clean}/7`], ...r.tasks.map(t => [t.task, `${t.pass}/${t.total}`])]) })),
    })), { min: 25, max: 50, step: 5, title: 'sampling sweep' });

    if ((D.m.videogen || []).length) {
      const G = {};
      for (const r of D.m.videogen) (G[[r.size, Math.round(r.clip_s), r.steps]] ??= []).push(r);
      const rows = Object.values(G).map(g => ({ r: g[0], n: g.length, mean: g.reduce((a, r) => a + r.total_s, 0) / g.length, lo: Math.min(...g.map(r => r.total_s)), hi: Math.max(...g.map(r => r.total_s)) })).sort((a, b) => a.mean - b.mean);
      hbar($('#c-vid'), rows.map(({ r, n, mean, lo, hi }) => { const label = `${Math.round(r.clip_s)} s, ${r.size.split('x')[1]}p, ${r.steps} steps`; return { label, value: mean / 60, text: fmt(mean / 60, 1) + ' min', href: '/doc/video-gen', tip: tipRows(label, [['time', n > 1 ? `${Math.round(lo)} to ${Math.round(hi)} s` : `${Math.round(mean)} s`], ['clips', n], ['size', r.size], ['one step', fmt(r.step_s, 1) + ' s']]) }; }), { title: 'minutes to make one clip', max: 10, step: 2, labW: 170 });
    }
    if (picRows().length) {
      const P = picRows();
      hbar($('#c-pic'), [...P].sort((a, b) => b.ok / b.n - a.ok / a.n).map(r => ({ label: r.label, value: r.ok / r.n * 100, text: Math.round(r.ok / r.n * 100) + '%', href: r.model ? '/model/' + r.model : fileHref(r.path), tip: picTip(r) })), { title: 'questions about pictures, % right', max: 100, step: 25, tickFmt: v => v + '%', labW: 260 });
      hbar($('#c-let'), [...P].sort((a, b) => a.min.k4 - b.min.k4 || b.ok - a.ok).map(r => ({ label: r.label, value: r.min.k4, text: r.min.k4 > 32 ? 'over 32 px' : r.min.k4 + ' px', href: r.model ? '/model/' + r.model : fileHref(r.path), tip: picTip(r) })), { title: 'smallest letters read, px', step: 8, labW: 260 });
    }

    // headline table from README
    const html = await loadDoc('readme');
    const tmp = document.createElement('div'); tmp.innerHTML = html;
    // match on the prefix: the heading carries a date range that changes as results are added
    const h = tmp.querySelector('[id^="headline-results"]');
    const link = $('#headline-link'); if (h && link) link.href = '/doc/readme/' + h.id;
    let n = h?.nextElementSibling, out = '';
    while (n && !/^H[12]$/.test(n.tagName)) { out += n.outerHTML; n = n.nextElementSibling; }
    const el = $('#headline'); if (el) el.innerHTML = `<div class="prose">${out}</div>`;
  }

  // ------------------------------------------------------------------ docs
  async function loadDoc(slug) {
    if (!docCache[slug]) {
      const r = await fetch(`/docs/${slug}.html`);
      if (!r.ok) throw new Error('doc not found: ' + slug);
      docCache[slug] = await r.text();
    }
    return docCache[slug];
  }
  let spy = null;
  async function doc(slug, anchor, same) {
    const d = docBySlug(slug);
    if (!d) { app.innerHTML = `<div class="wrap"><div class="empty">No such document.</div></div>`; return; }
    setTitle(d.title);
    if (same && app.dataset.doc === slug) { scrollToAnchor(anchor); return; }
    app.dataset.doc = slug;
    const html = await loadDoc(slug);
    const i = D.docs.indexOf(d), prev = D.docs[i - 1], next = D.docs[i + 1];
    const touched = d.links && d.links.length ? `<span>·</span><span>evidence: ${d.links.slice(0, 6).map(l => `<a href="/files/benchmarks/${esc(l)}/">${esc(l)}</a>`).join(', ')}${d.links.length > 6 ? ` +${d.links.length - 6}` : ''}</span>` : '';
    $('#sidedocs').innerHTML = `<nav class="docnav" aria-label="Write-ups">${projects().map(p => `<div class="navh">${esc(p.name)}</div>${D.docs.filter(x => x.project === p.id).map(x => `<a href="/doc/${x.slug}" class="${x.slug === slug ? 'on' : ''}">${esc(x.title.replace(/ — .*/, '').replace(/: .{30,}$/, ''))}<small>${esc(x.path.slice(p.prefix.length))}</small></a>`).join('')}`).join('')}</nav>`;
    app.innerHTML = `<div class="docs">
      <article class="article">
        <div class="docmeta"><span class="mono">${esc(d.path)}</span><span>·</span><span>${fmtInt(d.words)} words · ${Math.max(1, Math.round(d.words / 230))} min</span>${touched}<span style="margin-left:auto;display:flex;gap:6px"><a class="btn" href="/projects">${esc(projById(d.project)?.name || '')}</a>${d.gh ? `<a class="btn" href="${esc(d.gh)}" target="_blank" rel="noopener">${GH} GitHub</a>` : ''}<a class="btn" href="/raw/${esc(d.path)}" target="_blank">Markdown</a></span></div>
        <div class="prose" id="prose">${html}</div>
        <div class="pager">${prev ? `<a href="/doc/${prev.slug}"><small>← Previous</small>${esc(prev.title)}</a>` : '<span></span>'}${next ? `<a href="/doc/${next.slug}"><small>Next →</small>${esc(next.title)}</a>` : '<span></span>'}</div>
        ${footer()}
      </article>
      <nav class="doctoc" id="toc"><div class="navh">On this page</div>${d.toc.map(t => `<a class="l${t.level}" href="/doc/${slug}/${esc(t.id)}" data-id="${esc(t.id)}">${esc(t.title)}</a>`).join('')}</nav>
    </div>`;
    const prose = $('#prose');
    $$('h2[id],h3[id],h4[id]', prose).forEach(h => h.insertAdjacentHTML('afterbegin', `<a class="anchor" href="/doc/${slug}/${esc(h.id)}" aria-hidden="true">#</a>`));
    // ```mermaid blocks become diagrams; the library is fetched only on pages that have one.
    const mm = $$('pre code.language-mermaid', prose);
    mm.forEach(c => { const div = document.createElement('div'); div.className = 'mermaid'; div.textContent = c.textContent; c.parentElement.replaceWith(div); });
    if (mm.length) {
      const run = () => {
        const dark = (document.documentElement.dataset.theme || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light')) === 'dark';
        mermaid.initialize({ startOnLoad: false, theme: dark ? 'dark' : 'neutral', securityLevel: 'strict' });
        // one at a time with explicit ids: mermaid.run() derives ids from the clock and two
        // diagrams started in the same millisecond share an id and draw over each other
        (async () => {
          let i = 0;
          for (const el of $$('.mermaid', prose)) {
            try { el.innerHTML = (await mermaid.render(`mmd-${slug}-${i++}`.replace(/[^\w-]/g, '_'), el.textContent)).svg; } catch (e) { /* leave the source text */ }
          }
        })();
      };
      if (window.mermaid) run();
      else { const s = document.createElement('script'); s.src = 'https://cdnjs.cloudflare.com/ajax/libs/mermaid/10.9.1/mermaid.min.js'; s.onload = run; document.head.appendChild(s); }
    }
    if (window.hljs) $$('pre code', prose).forEach(c => { try { hljs.highlightElement(c); } catch (e) { /* unknown lang */ } });
    // scrollspy
    if (spy) spy.disconnect();
    const links = Object.fromEntries($$('#toc a').map(a => [a.dataset.id, a]));
    let active = null;
    spy = new IntersectionObserver(es => {
      for (const e of es) if (e.isIntersecting && links[e.target.id]) {
        active?.classList.remove('on'); active = links[e.target.id]; active.classList.add('on');
        const toc = $('#toc'); if (toc && (active.offsetTop < toc.scrollTop || active.offsetTop > toc.scrollTop + toc.clientHeight - 40)) toc.scrollTop = active.offsetTop - 120;
      }
    }, { rootMargin: '-60px 0px -75% 0px' });
    $$('h2[id],h3[id],h4[id]', prose).forEach(h => spy.observe(h));
    const nav = $('.docnav a.on'), side = $('#mainnav');   // scroll the sidebar only, never the page
    if (nav && (nav.offsetTop < side.scrollTop || nav.offsetTop > side.scrollTop + side.clientHeight - 40)) side.scrollTop = nav.offsetTop - side.clientHeight / 3;
    scrollToAnchor(anchor);
  }
  function scrollToAnchor(anchor) {
    if (!anchor) { scrollTo(0, 0); return; }
    const el = document.getElementById(anchor);
    if (!el) { scrollTo(0, 0); return; }
    requestAnimationFrame(() => { el.scrollIntoView({ block: 'start' }); el.classList.remove('flash'); void el.offsetWidth; el.classList.add('flash'); });
  }

  // ------------------------------------------------------------------ models
  function sortableTable(el, cols, rows, initial) {
    let key = initial?.key ?? cols[0].key, dir = initial?.dir ?? 'asc';
    const render = () => {
      const c = cols.find(c => c.key === key);
      const sv = r => c.sort ? c.sort(r) : r[key];
      const sorted = [...rows].sort((a, b) => {
        const x = sv(a), y = sv(b);
        if (x == null && y == null) return 0; if (x == null) return 1; if (y == null) return -1;
        const r = typeof x === 'string' ? x.localeCompare(y) : x - y;
        return dir === 'asc' ? r : -r;
      });
      el.innerHTML = `<div class="tbl"><table><thead><tr>${cols.map(c => `<th class="sort ${c.n ? 'n' : ''}" data-k="${c.key}" ${c.key === key ? `data-dir="${dir}"` : ''} title="${esc(c.title || '')}">${esc(c.label)}</th>`).join('')}</tr></thead><tbody>${sorted.map(r => `<tr>${cols.map(c => { const v = c.html(r); return `<td class="${c.n ? (v === '—' ? 'na' : 'n') : ''}">${v}</td>`; }).join('')}</tr>`).join('')}</tbody></table></div>`;
      $$('th.sort', el).forEach(th => th.onclick = () => { const k = th.dataset.k; if (k === key) dir = dir === 'asc' ? 'desc' : 'asc'; else { key = k; dir = cols.find(c => c.key === k).n ? 'desc' : 'asc'; } render(); });
    };
    render();
  }

  function modelsPage() {
    setTitle('Models');
    const M = models();
    const fams = [...new Set(M.map(m => m.family))].sort();
    app.innerHTML = `<div class="wrap">
      <div class="page-h"><h1>Models</h1><p>Every model folder under <a href="/files/benchmarks/">benchmarks/</a>, with the figures parsed straight out of its probe files. Click a column to sort, a model for its full record. Dashes mean the probe wasn't run for that build.</p></div>
      <div class="filters"><select id="fam"><option value="">All families</option>${fams.map(f => `<option>${esc(f)}</option>`).join('')}</select>
      <input type="search" id="mq" placeholder="Filter models…"><span class="count" id="mcount"></span></div>
      <div id="mt"></div>
      <div class="note" style="margin-top:18px">Throughput rows come from the probe run for that folder — single-card setups for most, so they don't match the two-card headline numbers. Code-quality baselines dated before ${CORRECTED} used two prompts that contradicted the stdlib and can be up to 2 checks low (see <a href="/doc/benchmarks-readme/the-two-probes-that-had-to-be-rebuilt">benchmarks/README</a>).</div>
      ${footer()}</div>`;
    const cols = [
      { key: 'model', label: 'Model', html: m => `<a href="/model/${esc(m.model)}">${esc(m.model)}</a>` },
      { key: 'family', label: 'Family', html: m => `<span class="pill">${esc(m.family)}</span>${m.model.endsWith('-strata') ? ' <a class="pill" href="/strata">Strata</a>' : ''}` },
      { key: 'tg', label: 'Gen tok/s', n: 1, sort: m => m.tput?.tg, html: m => m.tput ? fmt(m.tput.tg, 1) : '—' },
      { key: 'pp', label: 'Prefill tok/s', n: 1, sort: m => m.tput?.pp, html: m => m.tput?.pp ? fmt(m.tput.pp, 0) : '—' },
      { key: 'draft', label: 'MTP accept', n: 1, sort: m => m.tput?.draft, html: m => m.tput?.draft ? m.tput.draft + '%' : '—' },
      { key: 'kld', label: 'Mean KLD', n: 1, title: 'vs BF16, or vs Q8_0 where BF16 did not fit', sort: m => m.kldv?.kld, html: m => m.kldv ? `${m.kldv.kld.toFixed(4)}${m.kld.bf16 ? '' : ' <span class="pill">q8 ref</span>'}` : '—' },
      { key: 'cq', label: 'Code (baseline)', n: 1, sort: m => m.base?.pass, html: m => m.base ? `${m.base.pass}/50${cqCorrected(m.base) ? '' : ' <span class="pill warn" title="old prompts">old</span>'}<span class="minibar" style="width:${m.base.pass * 0.9}px"></span>` : '—' },
      { key: 'best', label: 'Code (best run)', n: 1, sort: m => m.best?.pass, html: m => m.best ? `<a href="${fileHref(m.best.path)}" title="${esc(m.best.label)}">${m.best.pass}/50</a>` : '—' },
      { key: 'seeds', label: 'Code (seed mean)', n: 1, title: 'mean ± sd over seeded runs at the preset sampler, thinking off', sort: m => m.seeds?.mean, html: m => m.seeds ? `${fmt(m.seeds.mean, 1)} ± ${fmt(m.seeds.sd, 1)} <span class="pill">n=${m.seeds.n}</span>` : '—' },
      { key: 'runs', label: 'Runs', n: 1, sort: m => m.code.length, html: m => m.code.length ? `<a href="/code/${esc(m.model)}">${m.code.length}</a>` : '—' },
      { key: 'tools', label: 'Tool calls', sort: m => m.tools ? (m.tools.ok ? 1 : 0) : null, html: m => m.tools ? `<a href="${fileHref(m.tools.path)}"><span class="pill ${m.tools.ok ? 'ok' : 'bad'}">${m.tools.ok ? '✓' : '✗'} ${m.tools.single ?? '?'} + ${m.tools.parallel ?? '?'}</span></a>` : '—' },
      { key: 'cdn', label: 'URLs live', n: 1, sort: m => m.cdn?.pct, html: m => m.cdn ? `${m.cdn.pct}%` : '—' },
      { key: 'fit', label: 'Max ctx', n: 1, sort: m => m.fit?.max_ctx, html: m => m.fit ? ctxK(m.fit.max_ctx) : '—' },
    ];
    const draw = () => {
      const f = $('#fam').value, q = $('#mq').value.toLowerCase();
      const rows = M.filter(m => (!f || m.family === f) && (!q || m.model.toLowerCase().includes(q)));
      $('#mcount').textContent = `${rows.length} of ${M.length}`;
      sortableTable($('#mt'), cols, rows, { key: 'tg', dir: 'desc' });
    };
    $('#fam').onchange = draw; $('#mq').oninput = draw; draw();
  }

  function modelPage(name) {
    const m = models().find(x => x.model === name);
    if (!m) { app.innerHTML = `<div class="wrap"><div class="empty">Unknown model ${esc(name)}. <a href="/models">All models</a></div></div>`; return; }
    setTitle(name);
    const files = D.files.filter(f => f.p.startsWith(`benchmarks/${name}/`) || f.p.startsWith(`benchmarks/q8ref/${name}/`));
    const docs = D.docs.filter(d => d.links.includes(name));
    const t = m.tput, k = m.kldv || m.kld.chat, b = m.base;   // chat-format KLD where no wikitext one was taken
    const runs = [...m.code].sort((a, b) => b.pass - a.pass);
    const spec = (D.m.spec || []).find(x => x.model === name);
    const eng = (D.m.engines || []).filter(x => (x.model === name || x.also === name) && x.arms.length);
    const mk = (D.m.moek || []).find(x => x.model === name);
    const pt = (D.m.prefixtier || []).filter(x => x.model === name);
    const rp = (D.m.replay || []).filter(x => x.model === name || x.also === name);
    const small = (D.m.small || []).find(x => x.model === name);
    const picAll = picRows(), pic = picAll.find(x => x.model === name), on = picRows('high').find(x => x.model === name), clips = (D.m.clips || []).filter(x => x.effort === 'none' && !x.tag), clip = clips.find(x => x.model === name);
    app.innerHTML = `<div class="wrap">
      <div class="page-h"><div class="eyebrow"><a href="/models">Models</a> / ${esc(m.family)}</div><h1 style="word-break:break-word">${esc(name)}</h1>
      <p>${t?.gguf || b?.gguf ? `<span class="mono">${esc(t?.gguf || b?.gguf)}</span>` : ''}${t?.flags ? ` · flags <code>${esc(t.flags)}</code>` : ''}${t?.ctx ? ` · ctx ${esc(t.ctx)}` : ''}</p></div>
      <div class="tiles">
        <div class="tile"><div class="v">${t ? fmt(t.tg, 1) : '—'}<small>tok/s</small></div><div class="k">Generation</div><div class="s">${t?.engine === 'strata' ? 'Strata, production config' : t?.draft ? `${/dflash|dspine/i.test(t.gguf || "") ? "draft" : "MTP"} accept ${t.draft}%` : t ? 'mean of ' + t.tg_runs.length + ' runs' : 'not probed'}</div></div>
        <div class="tile"><div class="v">${t?.pp ? fmt(t.pp, 0) : '—'}<small>tok/s</small></div><div class="k">Prefill</div><div class="s">${t?.vram ? fmtInt(t.vram) + ' MiB VRAM' : ''}</div></div>
        <div class="tile"><div class="v">${k ? k.kld.toFixed(4) : '—'}</div><div class="k">Mean KLD</div><div class="s">${k ? `${k.ref === 'chat' ? `<a href="/kld/chat">chat format</a>, vs ${esc(k.base)}` : `vs ${k.ref.toUpperCase()}`} · top-1 same ${k.same_top}%` : 'not measured'}</div></div>
        <div class="tile"><div class="v">${b ? b.pass : '—'}<small>/ 50</small></div><div class="k">Code quality (baseline)</div><div class="s">${b ? (cqCorrected(b) ? 'corrected prompts' : 'old prompts') : ''}${m.best && m.best !== b ? ` · best ${m.best.pass}` : ''}${m.seeds ? ` · ${m.seeds.n} seeds ${fmt(m.seeds.mean, 1)} ± ${fmt(m.seeds.sd, 1)}` : ''}</div></div>
        <div class="tile"><div class="v">${m.cdn ? m.cdn.pct + '%' : '—'}</div><div class="k">Emitted URLs that resolve</div><div class="s">${m.cdn ? `${m.cdn.ok}/${m.cdn.total}` : ''}</div></div>
        <div class="tile"><div class="v">${m.fit ? ctxK(m.fit.max_ctx) : '—'}</div><div class="k">Largest context that fit</div><div class="s">${m.fit ? 'from fit.txt' : ''}</div></div>
      </div>
      ${name.endsWith('-strata') ? `<div class="note">Runs on the Strata engine, not llama.cpp. ${t?.probe ? esc(t.probe) + '. ' : ''}<a href="/strata">Strata tuning, card split and expert-mode results →</a></div>` : ''}
      ${spec ? `<div class="card"><h3>Speculative decoding: drafter comparison</h3><p class="sub">Generation tok/s on the same target, 700 tokens, temp 0, thinking off; hover for draft acceptance and tokens per step. <a href="${fileHref(spec.path)}">${esc(spec.path)}</a></p><div class="legend">${SPEC_TASKS.map((k, i) => `<span><i style="background:var(--s${i + 1})"></i>${k}</span>`).join('')}</div><div id="c-spec"></div></div>` : ''}
      ${small ? `<div class="card"><h3>On smaller computers (${esc(small.when)})</h3><p class="sub">Writing speed in tok/s: six short requests each, thinking off. All of it was measured on this PC, so take it as an upper limit: the small cards are the R9700 using only so much of its memory, the rows without a card are the Ryzen 9800X3D with fewer cores, or without its newer instructions (AVX2). Hover for reading speed and memory. How to set it up: <a href="/doc/${esc(small.doc)}">${esc(small.doc)}</a> · <a href="${fileHref(small.path)}">${esc(small.path)}</a></p><div class="legend"><span><i style="background:var(--s1)"></i>with a graphics card</span><span><i style="background:var(--s2)"></i>processor alone</span></div><div id="c-small"></div></div>` : ''}
      ${rp.map((r, j) => `<div class="card"><h3>${esc(r.title)}</h3><p class="sub">${esc(r.note)} Hover for the time a step takes, tokens a step and passes. Write-up: <a href="/doc/${esc(r.doc)}">${esc(r.doc)}</a> · <a href="/files/${esc(r.dir)}/">${esc(r.dir)}/</a></p><div id="c-rp-${j}"></div><p class="sub">Wait for the first token of a follow-up turn, seconds (shorter is better):</p><div id="c-rpw-${j}"></div></div>`).join('')}
      ${eng.length ? eng.map((e, j) => `<div class="card"><h3>${esc(e.title)}</h3><p class="sub">${esc(e.note)} Write-up: <a href="/doc/${esc(e.doc)}">${esc(e.doc)}</a> · <a href="/files/${esc(e.run)}/">${esc(e.run)}/</a></p><div class="legend">${e.arms.map((a, i) => `<span><i style="background:var(--s${i + 1})"></i>${esc(a.label)}</span>`).join('')}</div><div id="c-eng-tg-${j}"></div><div id="c-eng-pp-${j}"></div></div>`).join('') : ''}
      ${pt.map((p, j) => `<div class="card"><h3>${esc(p.label)}: a conversation coming back from RAM (2026-12-18)</h3><p class="sub">Time to first token, thinking off, through the router. A is a ~${Math.round(p.arms[0].size / 1000)}K-token prompt; then other prompts of the same size push it out of the VRAM KV cache; A' is A again with a new question (a conversation picked up again), A'' once more right after. Without a host tier (prefix-cache-mib 0, the setting while the PC had 30 GiB of RAM) A' is prefilled again; with 16 GiB of pinned RAM it is restored. Write-up: <a href="/doc/${esc(p.doc)}">${esc(p.doc)}</a> · <a href="/files/${esc(p.dir)}/">${esc(p.dir)}/</a></p><div class="legend">${p.arms.map((a, i) => `<span><i style="background:var(--s${i + 1})"></i>${a.mib ? 'prefix tier ' + a.mib / 1024 + ' GiB' : 'no prefix tier'}</span>`).join('')}</div><div id="c-pt-${j}"></div></div>`).join('')}
      ${mk ? `<div class="card"><h3>Active experts k and Eq. 4 (2026-12-13)</h3><p class="sub">Stock is 8 of 256 experts per token. Eq. 4 (arXiv:2612.13386) keeps the trained top-8 router mass as the denominator. Accuracy: AIME 2025, HMMT Feb 2025 and MATH-500 level 5 (194 problems), thinking on, seeds 1 and 2 pooled, on an MI325X. KLD and speed: wikitext-2 and llama-batched-bench on the local cards. Write-up: <a href="/doc/${esc(mk.doc)}">${esc(mk.doc)}</a> · <a href="/files/${esc(mk.dir)}/">${esc(mk.dir)}/</a></p>
        <div class="grid2"><div><div class="legend">${['all', 'AIME 2025', 'HMMT 2025', 'MATH L5'].map((k, i) => `<span><i style="background:var(--s${i + 1})"></i>${k}</span>`).join('')}</div><div id="c-mk-acc"></div></div>
        <div><div id="c-mk-tok"></div><div id="c-mk-kld"></div></div></div>
        <div class="legend">${['1 sequence', '8', '32'].map((k, i) => `<span><i style="background:var(--s${i + 1})"></i>${k}</span>`).join('')}</div><div id="c-mk-tg"></div></div>` : ''}
      ${m.depth ? `<div class="card"><h3>Speed as the context grows</h3><p class="sub">Code-shaped filler of the given depth before the 700-token throughput prompt, temp 0, thinking off, prompt cache off, ${[...new Set(m.depth.pts.map(p => p.runs))].length > 1 ? 'runs per point in the tooltip' : `mean of ${m.depth.pts[0].runs} runs`}; every model with a depth sweep is drawn for comparison, this one in bold. ${m.depth.recall.map(r => `<a href="${fileHref(r.path)}">${r.kind === 'needle' ? 'Verbatim' : 'Semantic'} recall ${r.pass}/${r.total} at ${fmtInt(r.tokens)} tokens</a>`).join(' · ')} · <a href="${fileHref(m.depth.txt)}">${esc(m.depth.txt)}</a></p>
        <div class="legend">${(D.m.depthsweep || []).map((d, i) => `<span><i style="background:var(--s${i % 4 + 1})"></i>${d.model === name ? `<b>${esc(d.model)}</b>` : esc(d.model)}</span>`).join('')}</div>
        <div id="c-depth-tg"></div><div id="c-depth-pp"></div></div>` : ''}
      ${pic ? `<div class="card"><h3>Pictures${clip ? ' and video' : ''}</h3><p class="sub">Share of questions answered right, thinking off, through the router. Write-up: <a href="/doc/picture-test">picture-test</a> · <a href="${fileHref(pic.path)}">every reply</a></p><div class="legend"><span><i style="background:var(--s1)"></i>this model</span><span><i style="background:var(--s7)"></i>average of the ${clip ? 'others' : `other ${picAll.length - 1}`}</span></div><div id="c-mpic"></div><div class="foot">Smallest letters read: ${px(pic.min.hd)} on a full HD screenshot, ${px(pic.min.k4)} on a 4K one.${on ? ` With thinking on (high): ${PIC_SETS.filter(([k]) => on.sets[k]).map(([k, t]) => `${t} ${on.sets[k].join('/')}`).join(', ')}.` : ''}</div></div>` : ''}
      ${b ? `<div class="card"><h3>Code quality by task (baseline)</h3><p class="sub"><a href="${fileHref(b.path)}">${esc(b.path)}</a></p><div id="c-task"></div></div>` : ''}
      ${runs.length > 1 ? `<div class="section-h"><h2>All ${runs.length} code-quality runs</h2><a href="/code/${esc(name)}">Task matrix →</a></div><div id="c-runs" class="card"></div>` : ''}
      ${docs.length ? `<div class="section-h"><h2>Discussed in</h2></div><div class="doccards">${docs.map(d => `<a class="doccard" href="/doc/${d.slug}"><b>${esc(d.title)}</b><span>${esc(d.path)}</span></a>`).join('')}</div>` : ''}
      <div class="section-h"><h2>Files (${files.length})</h2><a href="/files/benchmarks/${esc(name)}/">Browse folder →</a></div>
      ${fileTable(files.slice(0, 200))}
      ${footer()}</div>`;
    if (spec) {
      const labels = [...new Set(spec.rows.map(r => r.label))], out = [];
      for (const l of labels) SPEC_TASKS.forEach((t, i) => {
        const r = spec.rows.find(x => x.label === l && x.task === t);
        out.push({ label: i === 0 ? l : '', value: r?.tg ?? null, cls: COLCLS[i], href: fileHref(spec.path),
          tip: tipRows(`${l} · ${t}`, [['generation', r ? fmt(r.tg, 1) + ' tok/s' : '—'], ['draft accepted', r?.acc != null ? r.acc + '%' : null], ['tokens per step (est.)', r?.tau], ['runs', r?.runs]]) });
      });
      hbar($('#c-spec'), out, { title: 'generation tok/s', dec: 1, rowH: 18, labW: 220 });
    }
    eng.forEach((e, j) => {
      // one bar per arm in each group; groups are tests, arms keep their colour across both charts
      const kib = n => n >= 1000 ? `~${Math.round(n / 1000)}K` : `${n}`;
      const grp = (title, pick) => e.arms.map((a, i) => { const p = pick(a); return { label: i === 0 ? title : '', value: p?.v ?? null, cls: COLCLS[i], href: fileHref(a.path),
        tip: tipRows(`${a.label} · ${title}`, [['tok/s', p ? fmt(p.v, p.v >= 1000 ? 0 : 1) : '—'], ['tokens', p?.n != null ? fmtInt(p.n) : null], ['engine', a.engine]]) }; });
      const tg = e.arms[0].decode != null ? [grp('decode, short prompt', a => ({ v: a.decode }))] : [];
      // the runs may have different lengths: pair the points by prompt length, not by position
      const near = (pts, n) => { const p = pts.filter(q => Math.abs(q.tokens / n - 1) < 0.25).sort((x, y) => Math.abs(x.tokens - n) - Math.abs(y.tokens - n))[0]; return p && { v: p.tps, n: p.tokens }; };
      e.arms[0].depth.forEach(d => tg.push(grp(`decode at ${kib(d.tokens)}`, a => near(a.depth, d.tokens))));
      e.arms[0].conc.forEach((c, k) => tg.push(grp(`${c.streams} stream${c.streams > 1 ? 's' : ''}, total`, a => a.conc[k] && { v: a.conc[k].tps })));
      hbar($(`#c-eng-tg-${j}`), tg.flat(), { title: 'generation tok/s', dec: 1, rowH: 18, labW: 170 });
      const pp = e.arms[0].prefill.map(d => grp(`prefill ${kib(d.tokens)}`, a => near(a.prefill, d.tokens)));
      if (pp.length) hbar($(`#c-eng-pp-${j}`), pp.flat(), { title: 'prefill tok/s', dec: 0, rowH: 18, labW: 170 });
    });
    if (small) hbar($('#c-small'), small.rows.map(x => ({ label: x.label, value: x.writes, cls: x.card_mib ? '' : 'alt', href: fileHref(small.path),
      tip: `<b>${esc(x.label)}</b><br>writes ${fmt(x.writes, 1)} tok/s (${fmt(Math.min(...Object.values(x.kinds)), 0)} to ${fmt(Math.max(...Object.values(x.kinds)), 0)} by kind of text)<br>reads ${fmtInt(x.reads)} tok/s<br>${x.card_mib ? fmt(x.card_mib / 1024, 1) + ' GB of the card' + (x.outside ? `, ${x.outside} of 24 layers' experts in RAM` : ', the whole model') : fmt(x.ram_mib / 1024, 1) + ' GB of RAM'}<br>conversation up to ${fmtInt(x.window)} tokens` })), { labW: 250, title: 'Writing speed by kind of computer' });
    rp.forEach((r, j) => hbar($(`#c-rp-${j}`), r.rows.map(x => ({ label: x.label, value: x.tps, dim: !x.best, href: fileHref(x.path),
      tip: tipRows(x.label, [['writing', fmt(x.tps, 1) + ' tok/s'], ['one step', x.ms != null ? fmt(x.ms, 1) + ' ms' : null], ['tokens a step', x.per != null ? fmt(x.per, 2) : null], ['first token, follow-up turn', fmt(x.warm, 2) + ' s'],
        ['reading an uncached conversation', fmtInt(x.cold) + ' tok/s'], ['passes / tokens', `${x.passes} / ${fmtInt(x.tokens)}`]]) })), { title: 'tok/s', dec: 0, rowH: 24, labW: 290 }));
    rp.forEach((r, j) => hbar($(`#c-rpw-${j}`), r.rows.map(x => ({ label: x.label, value: x.warm, text: fmt(x.warm, 2) + ' s', dim: !x.best, href: fileHref(x.path),
      tip: tipRows(x.label, [['first token, follow-up turn', fmt(x.warm, 2) + ' s'], ['reading an uncached conversation', fmtInt(x.cold) + ' tok/s']]) })),
      { title: 'seconds to the first token', dec: 2, rowH: 24, labW: 290, tickFmt: v => fmt(v, 1) }));
    pt.forEach((p, j) => {
      const names = p.arms[0].steps.map(x => x.name).filter(n => n === 'A' || n.startsWith("A'"));
      const lab = { "A": 'A, first time', "A'": "A', after the others", "A''": "A'', right after" };
      hbar($(`#c-pt-${j}`), names.flatMap(n => p.arms.map((a, i) => { const x = a.steps.find(y => y.name === n);
        return { label: i === 0 ? (lab[n] || n) : '', value: x?.ttft ?? null, text: x ? fmt(x.ttft, 1) + ' s' : '—', cls: COLCLS[i], href: fileHref(a.path),
          tip: tipRows(`${n} · ${a.mib ? 'tier ' + a.mib / 1024 + ' GiB' : 'no tier'}`, [['time to first token', x ? fmt(x.ttft, 2) + ' s' : '—'], ['prompt tokens', x ? fmtInt(x.tokens) : null], ['cached tokens', x?.cached != null ? fmtInt(x.cached) : null]]) }; })),
        { title: 'time to first token, seconds (lower is better)', dec: 1, rowH: 18, labW: 170 });
    });
    if (mk) {
      const tip = a => tipRows(a.label, [['correct, seed 1 / 2', a.correct ? `${a.correct[0]} / ${a.correct[1]} of ${a.n}` : null], ['all', a.acc ? a.acc.all + '%' : null],
        ['tokens, both seeds', a.tokens != null ? fmtInt(a.tokens) : null], ['answers cut off', a.trunc != null ? String(a.trunc) : null],
        ['KLD vs k=8', a.kld != null ? a.kld.toFixed(3) : null], ['PPL vs k=8', a.ppl_ratio != null ? (a.ppl_ratio >= 1 ? '+' : '') + fmt((a.ppl_ratio - 1) * 100, 1) + '%' : null],
        ['same top token', a.same_top != null ? a.same_top + '%' : null], ...Object.entries(a.tg || {}).map(([b, v]) => [`decode, ${b} seq`, fmt(v, 1) + ' tok/s'])]);
      const acc = mk.arms.filter(a => a.acc), sets = ['all', 'aime25', 'hmmt25', 'math5'];
      hbar($('#c-mk-acc'), acc.flatMap(a => sets.map((k, i) => ({ label: i === 0 ? a.label : '', value: a.acc[k], text: fmt(a.acc[k], 1) + '%', cls: COLCLS[i], href: fileHref(a.runs), tip: tip(a) }))),
        { title: 'accuracy, % correct', max: 100, step: 25, rowH: 16, labW: 150, tickFmt: v => v + '%' });
      const k8 = acc.find(a => a.arm === 'k8');
      hbar($('#c-mk-tok'), acc.map(a => ({ label: a.label, value: a.tokens / 1e6, text: fmt(a.tokens / 1e6, 2) + 'M' + (k8 && a !== k8 ? ` (${a.tokens >= k8.tokens ? '+' : ''}${fmt((a.tokens / k8.tokens - 1) * 100, 0)}%)` : ''), href: fileHref(a.runs), tip: tip(a) })),
        { title: 'tokens written, both seeds (millions)', dec: 2, rowH: 18, labW: 150 });
      hbar($('#c-mk-kld'), mk.arms.filter(a => a.kld != null && a.arm !== 'k8').map(a => ({ label: a.label, value: a.kld, text: `${a.kld.toFixed(3)} · PPL ${a.ppl_ratio >= 1 ? '+' : ''}${fmt((a.ppl_ratio - 1) * 100, 1)}%`, href: fileHref(a.kld_path), tip: tip(a) })),
        { title: 'KLD vs stock k=8 (wikitext-2)', dec: 3, rowH: 18, labW: 150 });
      const tgA = mk.arms.filter(a => a.tg && Object.keys(a.tg).length);
      hbar($('#c-mk-tg'), tgA.flatMap(a => ['1', '8', '32'].map((b, i) => ({ label: i === 0 ? a.label : '', value: a.tg[b] ?? null, cls: COLCLS[i], href: fileHref(a.bench_path), tip: tip(a) }))),
        { title: 'decode tok/s, R9700 + 9070 XT', dec: 1, rowH: 16, labW: 150 });
    }
    if (m.depth) for (const [id, k, lab] of [['#c-depth-tg', 'tg', 'generation tok/s'], ['#c-depth-pp', 'pp', 'prefill tok/s']]) {
      const pp = k === 'pp';
      scatter($(id), (D.m.depthsweep || []).map((d, i) => ({ name: d.model, cls: 's' + (i % 4 + 1), line: true,
        pts: d.pts.filter(p => !pp || p.depth > 1000).map((p, j, a) => ({ x: p.depth, y: p[k], label: d.model === name && j === a.length - 1 ? fmt(p[k], pp ? 0 : 1) : '',
          tip: tipRows(`${d.model}, ${fmtInt(p.depth)} tokens`, [['generation', fmt(p.tg, 1) + ' tok/s'], ['prefill', fmtInt(Math.round(p.pp)) + ' tok/s'], ['MTP draft accepted', p.draft != null ? p.draft + '%' : null], ['runs', p.runs], ['flags', d.flags], ['build', d.build], ['date', d.date]]) })) })),
        { xlin: true, xfmt: v => v ? Math.round(v / 1000) + 'K' : '0', xlab: 'context depth (tokens)', ylab: lab, h: 280, title: lab });
    }
    if (pic) {
      const share = x => x && x[1] ? x[0] / x[1] * 100 : null, avg = xs => { const v = xs.filter(x => x != null); return v.length ? v.reduce((a, x) => a + x, 0) / v.length : null; };
      const clipSet = (r, k) => Object.entries(r.sets).filter(([c]) => c.startsWith(k)).reduce((a, [, s]) => [a[0] + s[0], a[1] + s[1]], [0, 0]);
      const rows = [...PIC_SETS.map(([k, t]) => [t, pic.sets[k], avg(picAll.filter(r => r !== pic).map(r => share(r.sets[k])))]), ...(clip ? CLIP_SETS.map(([k, t]) => ['video: ' + t, clipSet(clip, k), avg(clips.filter(r => r !== clip).map(r => share(clipSet(r, k))))]) : [])];
      hbar($('#c-mpic'), rows.filter(r => r[1]).flatMap(([t, s, o]) => [{ label: t, value: share(s), text: `${s[0]}/${s[1]}`, tip: tipRows(t, [['this model', `${s[0]} of ${s[1]}`], ['average of the others', o == null ? null : Math.round(o) + '%']]) }, { label: '', value: o, text: o == null ? '' : Math.round(o) + '%', cls: 'c7', tip: tipRows(t, [['average of the others', o == null ? null : Math.round(o) + '%']]) }]), { title: 'questions about pictures, % right', max: 100, step: 25, tickFmt: v => v + '%', rowH: 18, labW: 210 });
    }
    if (b) hbar($('#c-task'), b.tasks.map(x => ({ label: x.task, value: x.pass / x.total * 100, text: `${x.pass}/${x.total}`, tip: tipRows(x.task, [['passed', `${x.pass}/${x.total}`], ['missed', x.missed.join(', ') || 'none']]) })), { max: 100, step: 25, tickFmt: v => v + '%' });
    if (runs.length > 1) hbar($('#c-runs'), runs.map(r => ({ label: r.label + (r.total !== 50 ? ` (${r.total})` : ''), value: r.pass / r.total * 50, text: `${r.pass}/${r.total}`, href: fileHref(r.path), dim: !cqCorrected(r), tip: tipRows(r.label, [['group', cqGroup(r)], ['score', `${r.pass}/${r.total}`], ['clean tasks', `${r.clean}/${r.ntasks}`], ['prompts', cqCorrected(r) ? 'corrected' : 'old'], ['file', r.path.split('/').slice(2).join('/')]]) })), { max: 50, step: 10, labW: 240 });
  }

  function fileTable(files) {
    if (!files.length) return '<div class="empty">No files.</div>';
    return `<div class="tbl"><table class="dirlist"><thead><tr><th>File</th><th>Model / probe</th><th>Date</th><th class="n">Size</th></tr></thead><tbody>${files.map(f => `<tr><td><a href="${fileHref(f.p)}">${esc(f.p.split('/').slice(1).join('/'))}</a></td><td class="mono">${esc(f.h?.model || '')}</td><td class="mono">${esc((f.h?.date || '').slice(0, 10))}</td><td class="n">${bytes(f.s)}</td></tr>`).join('')}</tbody></table></div>`;
  }

  // ------------------------------------------------------------------ code quality lab
  function codePage(pre) {
    setTitle('Code quality');
    const all = D.m.code.filter(r => r.folder !== 'raw');
    const tasks = ['glob_match', 'shlex_split', 'urljoin', 'textwrap', 'csv_rows', 'add_months', 'parse_qsl'];
    const ms = [...new Set(all.map(r => r.model))].sort();
    const groups = ['baseline', 'fixed prompts', 'strategies', 'sampling sweep', 'superseded'];
    app.innerHTML = `<div class="wrap">
      <div class="page-h"><h1>Code quality lab</h1><p>Each run asks the model to reimplement seven Python stdlib behaviours from scratch; its function is executed against the real one over edge cases and a seeded random batch. ${all.length} scored runs across ${ms.length} model builds — baselines, sampler sweeps, prompting strategies and oracle-select harnesses.</p></div>
      <div class="note">Two task prompts (shlex, textwrap) contradicted the stdlib until ${CORRECTED}; runs before that date can be up to 2 checks low on <code>dq_escapes</code> and <code>collapse</code>. <a href="/doc/benchmarks-readme/the-two-probes-that-had-to-be-rebuilt">Why</a>.</div>
      <div class="filters">
        <select id="cm"><option value="">All models</option>${ms.map(m => `<option ${m === pre ? 'selected' : ''}>${esc(m)}</option>`).join('')}</select>
        <div class="seg" id="cg"><button data-g="" class="on">All</button>${groups.map(g => `<button data-g="${g}">${g}</button>`).join('')}</div>
        <label><input type="checkbox" id="cfull" checked> 50-check runs only</label>
        <input type="search" id="cq" placeholder="Filter by run label…">
        <span class="count" id="ccount"></span>
      </div>
      <div class="seqlegend" style="margin-bottom:10px">share of a task's checks passed: <i style="background:var(--seq-0)"></i>0 <i style="background:var(--seq-1)"></i><i style="background:var(--seq-2)"></i><i style="background:var(--seq-3)"></i><i style="background:var(--seq-4)"></i><i style="background:var(--seq-5)"></i><i style="background:var(--seq-6)"></i>all · hover a cell for the missed checks</div>
      <div id="heat"></div>
      <div class="grid2" style="margin-top:20px">
        <div class="card"><h3>Hardest checks</h3><p class="sub">How often each check was missed across the runs shown.</p><div id="c-miss"></div></div>
        <div class="card"><h3>Pass rate by task</h3><p class="sub">Mean share of checks passed across the runs shown.</p><div id="c-taskavg"></div></div>
      </div>
      ${footer()}</div>`;
    let g = '';
    $$('#cg button').forEach(b => b.onclick = () => { $$('#cg button').forEach(x => x.classList.toggle('on', x === b)); g = b.dataset.g; draw(); });
    const draw = () => {
      const m = $('#cm').value, q = $('#cq').value.toLowerCase(), full = $('#cfull').checked;
      const rows = all.filter(r => (!m || r.model === m) && (!g || cqGroup(r) === g) && (!full || r.total === 50) && (!q || (r.label + ' ' + r.path).toLowerCase().includes(q))).sort((a, b) => b.pass / b.total - a.pass / a.total || a.model.localeCompare(b.model));
      $('#ccount').textContent = `${rows.length} runs`;
      const cell = (r, t) => {
        const x = r.tasks.find(y => y.task === t); if (!x) return '<td class="c l0">—</td>';
        const f = x.pass / x.total, l = f === 1 ? 6 : f === 0 ? 0 : Math.min(5, 1 + Math.floor(f * 5));
        return `<td class="c l${l}" data-tip="${esc(JSON.stringify([r.label, t, x.pass, x.total, x.missed, x.note || '']))}">${x.pass}/${x.total}</td>`;
      };
      $('#heat').innerHTML = rows.length ? `<div class="tbl heat"><table><thead><tr><th>Run</th><th>Group</th><th class="n">Score</th>${tasks.map(t => `<th style="text-align:center">${t}</th>`).join('')}</tr></thead><tbody>${rows.map(r => `<tr><td class="run"><a href="${fileHref(r.path)}">${esc(r.label)}</a><small>${esc(r.model)} · ${esc(r.date.slice(0, 10))}${cqCorrected(r) ? '' : ' · old prompts'}</small></td><td><span class="pill">${esc(cqGroup(r))}</span></td><td class="n"><b>${r.pass}</b>/${r.total}</td>${tasks.map(t => cell(r, t)).join('')}</tr>`).join('')}</tbody></table></div>` : '<div class="empty">No runs match.</div>';
      const miss = {}, avg = {};
      for (const r of rows) for (const x of r.tasks) { for (const c of x.missed) miss[`${x.task}.${c}`] = (miss[`${x.task}.${c}`] || 0) + 1; (avg[x.task] ??= []).push(x.pass / x.total); }
      const top = Object.entries(miss).sort((a, b) => b[1] - a[1]).slice(0, 14);
      const mc = $('#c-miss'); mc._bound = false; mc.replaceWith(mc.cloneNode()); // reset listeners
      const tc = $('#c-taskavg'); tc.replaceWith(tc.cloneNode());
      redraws.length = 0;
      if (top.length) hbar($('#c-miss'), top.map(([k, v]) => ({ label: k, value: v, text: `${v} of ${rows.length}`, tip: tipRows(k, [['missed in', `${v} runs`], ['share', Math.round(v / rows.length * 100) + '%']]) })), { labW: 190, dec: 0 }); else $('#c-miss').innerHTML = '<div class="empty">No misses.</div>';
      if (rows.length) hbar($('#c-taskavg'), tasks.filter(t => avg[t]).map(t => { const v = avg[t].reduce((a, b) => a + b, 0) / avg[t].length * 100; return { label: t, value: v, text: Math.round(v) + '%', tip: tipRows(t, [['mean pass rate', v.toFixed(1) + '%'], ['runs', avg[t].length]]) }; }).sort((a, b) => a.value - b.value), { max: 100, step: 25, tickFmt: v => v + '%' });
      if (pre !== m) history.replaceState(null, '', '/code' + (m ? '/' + m : ''));
    };
    bindTips($('#heat'), s => { const [l, t, p, n, mi, note] = JSON.parse(s); return tipRows(`${l} · ${t}`, [['passed', `${p}/${n}`], ['missed', mi.join(', ') || 'none']]) + (note ? `<div style="margin-top:6px;color:var(--ink-2);font-family:var(--mono);font-size:11px">${esc(note)}</div>` : ''); });
    $('#cm').onchange = draw; $('#cq').oninput = draw; $('#cfull').onchange = draw; draw();
  }

  // ------------------------------------------------------------------ KLD
  function kldPage(initRef) {
    setTitle('Quant fidelity');
    const rows = D.m.kld.filter(r => r.kld > 0);
    app.innerHTML = `<div class="wrap">
      <div class="page-h"><h1>Quantization fidelity</h1><p>KL divergence of each GGUF quant's next-token distribution against an unquantised reference, over 200 × 512-token chunks of wiki.test. Mean KLD is the headline; the 99th percentile shows how bad the tail gets; "same top" is how often the quant picks the reference's argmax token. BF16 stopped fitting the 32 GB host, so later runs use a Q8_0 reference, which reproduces BF16 figures within 1.5% (<a href="/doc/gsq-rco">gsq-rco.md</a>).</p></div>
      <div class="filters"><div class="seg" id="kr"><button data-r="bf16" class="on">vs BF16</button><button data-r="q8_0">vs Q8_0</button><button data-r="chat">Chat-format</button><button data-r="">All wikitext</button></div><span class="count" id="kcount"></span></div>
      <div class="note" id="kchat" style="display:none">Chat-format KLD (<a href="${fileHref('benchmarks/chat-kld.py')}">chat-kld.py</a>): the reference model answers 32 chat prompts greedily, then each quant is teacher-forced along that answer with top-100 logprobs (top-20 for the Qwen4 rows: Radiance serves at most 20, so llama.cpp's files there used 20 too). Used where wikitext gives an unusable reference — Gemma 4 instruct models score PPL in the hundreds on raw wikitext. A top-100 approximation that reads ~0.6× the wikitext mean KLD on the same files, so compare these rows only with each other. Reference per row in the tooltip.</div>
      <div class="grid2"><div class="card"><h3>Mean KLD</h3><p class="sub">Log scale; lower is closer to the reference.</p><div id="c-k1"></div></div>
      <div class="card"><h3>Top-token agreement</h3><p class="sub">Share of positions where the quant's top token matches the reference's.</p><div id="c-k2"></div></div></div>
      <div id="kt" style="margin-top:16px"></div>
      <div class="note">The BF16-control row (KLD 0) confirms the harness: BF16 scored against itself is identical. Excluded from charts.</div>
      ${footer()}</div>`;
    let ref = ['bf16', 'q8_0', 'chat'].includes(initRef) ? initRef : 'bf16';
    $$('#kr button').forEach(x => x.classList.toggle('on', x.dataset.r === ref));
    const draw = () => {
      $('#kchat').style.display = ref === 'chat' ? '' : 'none';
      const rs = rows.filter(r => ref ? r.ref === ref : r.ref !== 'chat').sort((a, b) => a.kld - b.kld);
      $('#kcount').textContent = `${rs.length} measurements`;
      const lab = r => (r.folder === 'raw' ? r.model.replace('/raw/', '') : r.model).replace('-abliterated-', ' ').replace('qwen3.8-27B-', 'Q3.8-27B ').replace('qwen3.6-35B-A3B-', 'Q3.6-35B ').replace('qwen4-35B-A3B-radiance-', 'Qwen4 ')
        .replace('glimmer-1.5-uncensored-', 'glimmer ').replace('huihui-glimmer-1.5 radiance-IQ4R-V4', 'huihui-glimmer IQ4R-V4').replace('IQ4R-V4-attention-uncalibrated', 'first build').replace('IQ4R-V4-i8head-both-cards-as-released', 'both cards, bug').replace('IQ4R-V4-i8head-both-cards-fixed', 'both cards, fixed').replace(/^(glimmer|huihui-.*) radiance-/, '$1 ');
      redraws.length = 0;
      for (const id of ['#c-k1', '#c-k2']) { const c = $(id); c.replaceWith(c.cloneNode()); }
      const tipOf = r => tipRows(r.model, [['reference', r.ref === 'chat' ? 'chat-format vs ' + r.base : r.ref], ['mean KLD', r.kld.toFixed(6)], ['median KLD', r.median], ['99th pct KLD', r.kld99], ['same top token', r.same_top + '%'], ['PPL(Q)/PPL(base)', r.ppl_ratio ?? '—'], ['RMS Δp', r.rms_dp != null ? r.rms_dp + '%' : '—'], ['date', r.date ? r.date.slice(0, 10) : '—']]);
      hbar($('#c-k1'), rs.map(r => ({ label: lab(r) + (ref ? '' : ` (${r.ref})`), value: r.kld, text: r.kld.toFixed(4), href: fileHref(r.path), tip: tipOf(r) })), { log: true, labW: 200, tickFmt: v => String(v) });
      const rs2 = [...rs].sort((a, b) => b.same_top - a.same_top);
      hbar($('#c-k2'), rs2.map(r => ({ label: lab(r) + (ref ? '' : ` (${r.ref})`), value: r.same_top, text: r.same_top.toFixed(1) + '%', href: fileHref(r.path), tip: tipOf(r) })), { max: 100, step: 20, labW: 200, tickFmt: v => v + '%' });
      sortableTable($('#kt'), [
        { key: 'model', label: 'Quant', html: r => `<a href="${fileHref(r.path)}">${esc(r.model)}</a>` },
        { key: 'ref', label: 'Reference', html: r => `<span class="pill">${esc(r.ref)}</span>` },
        { key: 'kld', label: 'Mean KLD', n: 1, html: r => r.kld.toFixed(6) },
        { key: 'median', label: 'Median', n: 1, html: r => r.median?.toFixed(6) ?? '—' },
        { key: 'kld99', label: '99% KLD', n: 1, html: r => r.kld99?.toFixed(4) ?? '—' },
        { key: 'same_top', label: 'Same top', n: 1, html: r => r.same_top != null ? r.same_top.toFixed(2) + '%' : '—' },
        { key: 'ppl_ratio', label: 'PPL ratio', n: 1, html: r => r.ppl_ratio?.toFixed(4) ?? '—' },
        { key: 'rms_dp', label: 'RMS Δp', n: 1, html: r => r.rms_dp != null ? r.rms_dp.toFixed(2) + '%' : '—' },
        { key: 'date', label: 'Date', html: r => `<span class="mono">${esc(r.date.slice(0, 10))}</span>` },
      ], rs, { key: 'kld', dir: 'asc' });
    };
    $$('#kr button').forEach(b => b.onclick = () => { $$('#kr button').forEach(x => x.classList.toggle('on', x === b)); ref = b.dataset.r; draw(); });
    draw();
  }


  // ------------------------------------------------------------------ projects
  function projectCards() {
    return `<div class="projcards">${projects().map(p => {
      const ds = D.docs.filter(d => d.project === p.id);
      const words = ds.reduce((a, d) => a + d.words, 0);
      return `<div class="projcard"><div class="eyebrow">${esc(p.name)}</div><h3><a href="/doc/${ds[0]?.slug || ''}">${esc(p.title)}</a></h3><p>${esc(p.blurb)}</p>
        <div class="pstats"><span><b>${ds.length}</b> write-ups</span><span><b>${fmtInt(Math.round(words / 1000))}K</b> words</span><span><b>${fmtInt(p.files)}</b> files</span><span><b>${fmtInt(p.commits)}</b> commits${p.subdir ? ` to ${esc(p.subdir)}/` : ''}</span></div>
        <div class="pact"><a class="btn" href="/doc/${ds[0]?.slug || ''}">Read</a>${p.id === 'densemoe' ? '<a class="btn" href="/densemoe">Results</a>' : p.id === 'strataoss' ? '<a class="btn" href="/strata-oss">Results</a>' : p.id === 'photon' ? '<a class="btn" href="/photon">Results</a>' : p.id === 'bench' ? '<a class="btn" href="/models">Results</a>' : ''}<a class="btn" href="/files/${esc(p.prefix || 'benchmarks/')}">Files</a><a class="btn" href="${p.url}" target="_blank" rel="noopener">${GH} ${esc(p.repo)}</a></div>
        <div class="plast">Last change ${esc((p.commit_date || '').slice(0, 10))}: <a href="${p.url}/commit/${p.commit}" target="_blank" rel="noopener">${esc(p.commit_msg.length > 90 ? p.commit_msg.slice(0, 90) + '…' : p.commit_msg)}</a></div></div>`;
    }).join('')}</div>`;
  }
  // apps a local model built unattended; each has its own repo and a page that runs it
  const DEMO_INFO = {
    pagoda: { title: 'Pagoda garden', model: 'Qwen3.8-27B Q8_0', blurb: 'A real-time Three.js scene with a pagoda, pond, lanterns and a day-night cycle, built from a written brief in 16 tasks. The model could not see, so it judged its work from pixel statistics.' },
    boids: { title: 'Boids flocking', model: 'Ternary-Bonsai-2.5-27B Q2_0', blurb: 'A boids simulation in a Web Worker with a spatial grid, obstacle avoidance and live controls, built in 10 tasks. On the vision preset, it reviewed its own screenshots.' },
  };
  function demoCards() {
    const ds = (D.m.demos || []).filter(d => d.repo && DEMO_INFO[d.id]);
    if (!ds.length) return '';
    return `<div class="section-h"><h2>Demo repositories</h2></div>
      <p class="sub" style="color:var(--ink-2);margin:-6px 0 14px">Apps a local model built unattended with the Pi coding agent, each in its own repository. The site serves each run's final commit unchanged.</p>
      <div class="projcards">${ds.map(d => { const I = DEMO_INFO[d.id], R = d.stats, gh = `https://github.com/${esc(d.repo)}`;
        return `<div class="projcard"><div class="eyebrow">${esc(d.repo.split('/').pop())}</div><h3><a href="/${esc(d.id)}">${esc(I.title)}</a></h3><p>${esc(I.blurb)}</p>
          <div class="pact"><a class="btn" href="/${esc(d.id)}">Run it</a><a class="btn" href="${gh}" target="_blank" rel="noopener">${GH} ${esc(d.repo)}</a></div>
          <div class="plast">${esc(I.model)}${R ? ` · ${fmt(R.wall_hours, 1)} h · ${R.tasks.length} tasks · ${R.sessions} sessions` : ''} · served from <a class="mono" href="${gh}/commit/${esc(d.commit)}" target="_blank" rel="noopener">${esc(d.commit)}</a></div></div>`; }).join('')}</div>`;
  }
  function projectsPage() {
    setTitle('Projects');
    app.innerHTML = `<div class="wrap">
      <div class="page-h"><h1>Projects</h1><p>${['Zero','One','Two','Three','Four','Five','Six','Seven','Eight','Nine'][projects().length] || projects().length} public repositories, one machine (Ryzen 7 9800X3D, RX 9070 XT + Radeon AI PRO R9700). Each write-up below is rendered from its repository; every file links back to GitHub.</p></div>
      ${projectCards()}
      ${demoCards()}
      ${projects().map(p => `<div class="section-h"><h2>${esc(p.title)}</h2><a href="${p.url}" target="_blank" rel="noopener">${GH} ${esc(p.repo)}</a></div>
        <div class="tbl"><table><thead><tr><th>Write-up</th><th>File</th><th class="n">Words</th><th></th></tr></thead><tbody>${D.docs.filter(d => d.project === p.id).map(d => `<tr><td><a href="/doc/${d.slug}">${esc(d.title)}</a></td><td class="mono">${esc(d.path.slice(p.prefix.length))}</td><td class="n">${fmtInt(d.words)}</td><td>${d.gh ? `<a href="${esc(d.gh)}" target="_blank" rel="noopener">${GH}</a>` : ''}</td></tr>`).join('')}</tbody></table></div>`).join('')}
      ${footer()}</div>`;
  }


  // ------------------------------------------------------------------ scatter
  /* series: [{name, cls, pts:[{x, y, label, tip, href}]}]; x on a log scale */
  function scatter(el, series, o = {}) {
    const draw = () => {
      const W = Math.max(300, el.clientWidth || 600), H = o.h || 320, L = 46, R = 70, T = 12, B = 34;
      const pts = series.flatMap(s => s.pts);
      const xs = pts.map(p => p.x), ys = pts.map(p => p.y).concat((o.hlines || []).map(h => h.y));
      // o.xticks: log x spanning those ticks; o.ylog: log y; o.hlines: dashed reference lines [{y, label}]
      const lx0 = o.xticks ? Math.log10(Math.min(...xs, ...o.xticks)) - 0.06 : Math.floor(Math.log10(Math.min(...xs)));
      const lx1 = o.xticks ? Math.log10(Math.max(...xs, ...o.xticks)) + 0.06 : Math.ceil(Math.log10(Math.max(...xs)));
      const y1 = (o.ymax ?? Math.max(...ys) * 1.12), y0 = o.ymin ?? 0;
      const ly0 = Math.log10(Math.min(...ys)) - 0.1, ly1 = Math.log10(Math.max(...ys)) + 0.1;
      const xmax = o.xlin ? Math.max(...xs) * 1.04 : 0;
      const sx = v => o.xlin ? L + v / xmax * (W - L - R) : L + (Math.log10(v) - lx0) / (lx1 - lx0) * (W - L - R);
      const sy = o.ylog ? v => T + (1 - (Math.log10(v) - ly0) / (ly1 - ly0)) * (H - T - B) : v => T + (1 - (v - y0) / (y1 - y0)) * (H - T - B);
      let s = `<svg viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="${esc(o.title || 'scatter')}">`;
      if (o.xlin) { const xst = niceStep(xmax); for (let v = 0; v <= xmax; v += xst) { const x = sx(v); s += `<line class="gl" x1="${x}" x2="${x}" y1="${T}" y2="${H - B}"/><text class="tick" x="${x}" y="${H - B + 16}" text-anchor="middle">${o.xfmt ? o.xfmt(v) : fmtInt(v)}</text>`; } }
      else if (o.xticks) for (const t of o.xticks) { const x = sx(t); s += `<line class="gl" x1="${x}" x2="${x}" y1="${T}" y2="${H - B}"/><text class="tick" x="${x}" y="${H - B + 16}" text-anchor="middle">${o.xfmt ? o.xfmt(t) : fmtInt(t)}</text>`; }
      else for (let e = lx0; e <= lx1; e++) { const x = sx(10 ** e); s += `<line class="gl" x1="${x}" x2="${x}" y1="${T}" y2="${H - B}"/><text class="tick" x="${x}" y="${H - B + 16}" text-anchor="middle">${10 ** e >= 1 ? 10 ** e : (10 ** e).toFixed(-e)}</text>`; }
      if (o.ylog) for (let e = Math.ceil(ly0); e <= Math.floor(ly1); e++) { const y = sy(10 ** e); s += `<line class="gl" x1="${L}" x2="${W - R}" y1="${y}" y2="${y}"/><text class="tick" x="${L - 6}" y="${y + 4}" text-anchor="end">${10 ** e >= 1 ? 10 ** e : (10 ** e).toFixed(-e)}</text>`; }
      else { const st = niceStep(y1 - y0);
        for (let v = Math.ceil(y0 / st) * st; v <= y1; v += st) { const y = sy(v); s += `<line class="gl" x1="${L}" x2="${W - R}" y1="${y}" y2="${y}"/><text class="tick" x="${L - 6}" y="${y + 4}" text-anchor="end">${fmtInt(v)}</text>`; } }
      for (const h of o.hlines || []) { const y = sy(h.y); s += `<line x1="${L}" x2="${W - R}" y1="${y}" y2="${y}" stroke="var(--muted)" stroke-width="1.2" stroke-dasharray="5 4"/><text class="tick" x="${W - R + 5}" y="${y + 4}">${esc(h.label)}</text>`; }
      s += `<text class="tick" x="${(L + W - R) / 2}" y="${H - 4}" text-anchor="middle">${esc(o.xlab || '')}</text>`;
      s += `<text class="tick" transform="translate(12 ${(T + H - B) / 2}) rotate(-90)" text-anchor="middle">${esc(o.ylab || '')}</text>`;
      series.forEach((se, si) => {
        if (se.line && se.pts.length > 1) { const ps = [...se.pts].sort((a, b) => a.x - b.x); s += `<path d="M${ps.map(p => `${sx(p.x)},${sy(p.y)}`).join('L')}" fill="none" stroke="var(--${se.cls || 's1'})" stroke-width="2" opacity=".55"/>`; }
        se.pts.forEach((p, pi) => {
          s += `<circle cx="${sx(p.x)}" cy="${sy(p.y)}" r="6" fill="var(--${se.cls || 's1'})" stroke="var(--surface)" stroke-width="2" data-tip="${si}:${pi}" style="cursor:${p.href ? 'pointer' : 'default'}" ${p.href ? `data-href="${esc(p.href)}"` : ''}/>`;
          if (p.label) s += `<text class="lbl" x="${sx(p.x) + (p.lpos === 'left' ? -9 : 9)}" y="${sy(p.y) + 4}"${p.lpos === 'left' ? ' text-anchor="end"' : ''} style="font-size:11.5px">${esc(p.label)}</text>`;
        });
      });
      el.innerHTML = s + '</svg>';
    };
    el.classList.add('chart'); draw(); redraws.push({ el, draw });
    if (!el._bound) {
      el._bound = true;
      bindTips(el, k => { const [i, j] = k.split(':').map(Number); return series[i].pts[j].tip; });
      el.addEventListener('click', e => { const g = e.target.closest('[data-href]'); if (g) go(g.dataset.href); });
    }
  }
  const freshChart = id => { const c = $(id); const n = c.cloneNode(false); c.replaceWith(n); return n; };


  // ------------------------------------------------------------------ strata-oss (gpt-oss engine)
  function strataOssPage() {
    setTitle('strata-oss');
    const S = D.m.strataoss, P = projById('strataoss');
    if (!S) { app.innerHTML = `<div class="wrap"><div class="empty">Strata-oss findings were not found at build time.</div></div>`; return; }
    const docHref = id => `/doc/${S.doc}/${id}`;
    const allT = S.sections.flatMap(sec => sec.tables.map(t => ({ sec, t })));
    const findRow = (re, colRe) => {
      for (const { t } of allT) {
        const ci = t.head.findIndex((h, i) => i && colRe.test(h)); if (ci < 0) continue;
        const r = t.rows.find(r => re.test(r[0].t)); if (r && r[ci]?.v != null) return r[ci];
      }
      return null;
    };
    const fin = S.sections.find(x => /^17\./.test(x.title));
    const ft = fin?.tables[0];
    const cell = (re, col) => { if (!ft) return null; const ci = ft.head.findIndex(h => h === col); const r = ft.rows.find(r => re.test(r[0].t)); return r?.[ci] || null; };
    const so = cell(/^output, prose/, 'strata-oss'), lc = cell(/^output, prose/, 'llama.cpp'), eg = cell(/^output after a 1K/, 'strata-oss + EAGLE3');
    const p1 = cell(/^prompt 1K/, 'strata-oss'), p1l = cell(/^prompt 1K/, 'llama.cpp'), p16 = cell(/^prompt 16K/, 'strata-oss');
    const par = findRow(/^8 /, /^total tok\/s/);
    const tv = c => c ? c.t.replace(/\*\*/g, '') : '—';
    app.innerHTML = `<div class="wrap">
      <div class="page-h"><div class="eyebrow"><a href="/projects">Projects</a> / ${esc(P?.name || 'Strata-oss')}</div><h1>strata-oss: gpt-oss-120b on one desktop PC</h1>
      <p>A gpt-oss engine on Strata's mechanism: the most-routed experts in VRAM across both cards, the rest computed by the CPU from page-locked RAM, missing prompt experts streamed over PCIe. Every number below is parsed from the tables in <a href="/doc/${S.doc}">FINDINGS.md</a>, the step-by-step measurement log; hover a bar for the cell as written, click for its section. Design: <a href="/doc/strata-oss-oss-paper-strata-oss">the paper</a> · ${P ? `<a href="${P.url}/tree/${P.branch}/oss" target="_blank" rel="noopener">${GH} GitHub</a>` : ''}</p></div>
      <div class="tiles">
        <div class="tile"><div class="v">${tv(so)}<small>tok/s</small></div><div class="k">120b output, prose</div><div class="s">llama.cpp best split: ${tv(lc)}${so?.v && lc?.v ? ` · ${fmt(so.v / lc.v, 1)}×` : ''}</div></div>
        <div class="tile"><div class="v">${tv(eg)}<small>tok/s</small></div><div class="k">With EAGLE3, after a 1K prompt</div><div class="s">greedy output unchanged</div></div>
        <div class="tile"><div class="v">${tv(p1)}<small>tok/s</small></div><div class="k">Prompt, 1K tokens</div><div class="s">llama.cpp: ${tv(p1l)}</div></div>
        <div class="tile"><div class="v">${tv(p16)}<small>tok/s</small></div><div class="k">Prompt, 16K tokens</div><div class="s">PCIe 5.0 x8 per card is the wall</div></div>
        <div class="tile"><div class="v">${par ? tv(par) : '—'}<small>tok/s</small></div><div class="k">8 conversations at once</div><div class="s">total, 16K context per slot</div></div>
      </div>
      ${ft ? `<div class="section-h"><h2>Final build against llama.cpp</h2><a href="${docHref(fin.id)}">§17 →</a></div>
      <div class="grid2"><div class="card"><h3>Output speed</h3><p class="sub">gpt-oss-120b, greedy, low reasoning effort, saved profile, 300 tokens.</p>${legendFor(ft)}<div id="o-out"></div></div>
      <div class="card"><h3>Prompt reading</h3><p class="sub">tok/s; llama.cpp is its pp512 with the best hybrid split.</p>${legendFor(ft)}<div id="o-pp"></div></div></div>` : ''}
      <div class="section-h"><h2>The findings log, table by table</h2><a href="/doc/${S.doc}">Read FINDINGS.md →</a></div>
      <div id="o-tables"></div>
      ${S.figures?.length ? `<div class="section-h"><h2>Figures from the paper</h2><a href="/doc/strata-oss-oss-paper-strata-oss">Paper →</a></div>
      <div class="figs">${S.figures.map(f => `<a class="card fig" href="/files/${esc(f)}"><img src="/raw/${esc(f)}" alt="${esc(f.split('/').pop())}" loading="lazy"></a>`).join('')}</div>` : ''}
      ${footer()}</div>`;

    if (ft) {
      const outRows = ft.rows.filter(r => /^output/.test(r[0].t)), ppRows = ft.rows.filter(r => /^prompt/.test(r[0].t));
      hbar($('#o-out'), groupedRows(ft, outRows, ft.numeric, fin), { labW: 200, rowH: 20 });
      hbar($('#o-pp'), groupedRows(ft, ppRows, ft.numeric, fin), { labW: 200, rowH: 20 });
    }
    findingsTables($('#o-tables'), S, fin);
  }
  // one card per numeric table of a findings log (S = {doc, sections}), skipping section `skip`
  function findingsTables(host, S, skip) {
    const docHref = id => `/doc/${S.doc}/${id}`;
    S.sections.flatMap(sec => sec.tables.map(t => ({ sec, t }))).forEach(({ sec, t }) => {
      if (sec === skip) return;
      if (!t.numeric.length) return;
      const cmp = comparableCols(t);
      const pref = t.numeric.findIndex(k => /tok\/s|output|prompt/i.test(t.head[k]));
      const modes = [...(cmp ? [{ id: 'all', label: 'Compare ' + cmp.map(k => t.head[k].replace(/\*\*|`/g, '')).join(' vs ') }] : []), ...t.numeric.map(k => ({ id: String(k), label: t.head[k].replace(/\*\*|`/g, '') }))];
      const def = cmp ? 'all' : String(t.numeric[Math.max(0, pref)]);
      const card = document.createElement('div');
      card.className = 'card'; card.style.marginBottom = '16px';
      card.innerHTML = `<h3><a href="${docHref(sec.id)}">${esc(sec.title)}</a></h3><p class="sub">${esc(t.head[0].replace(/\*\*|`/g, '') || 'Rows')} · ${t.rows.length} rows</p>
        ${modes.length > 1 ? `<div class="filters"><div class="seg">${modes.map(m => `<button data-m="${esc(m.id)}" class="${m.id === def ? 'on' : ''}">${esc(m.label)}</button>`).join('')}</div></div>` : ''}
        <div class="leg"></div><div class="ch"></div>
        <details class="raw"><summary>Table as written</summary><div class="tbl"><table><thead><tr>${t.head.map(h => `<th>${esc(h.replace(/\*\*|`/g, ''))}</th>`).join('')}</tr></thead><tbody>${t.rows.map(r => `<tr>${r.map(c => `<td>${esc(c.t.replace(/\*\*|`/g, ''))}</td>`).join('')}</tr>`).join('')}</tbody></table></div></details>`;
      host.appendChild(card);
      const draw = m => {
        const old = $('.ch', card), el = old.cloneNode(false); old.replaceWith(el);
        if (m === 'all') {
          $('.leg', card).innerHTML = legendFor(t, cmp);
          // rows on a much smaller scale (e.g. "tokens a step" beside tok/s) would vanish: list them instead
          const rmax = r => Math.max(0, ...cmp.map(k => r[k]?.v ?? 0)), top = Math.max(...t.rows.map(rmax));
          const keep = t.rows.filter(r => rmax(r) >= top / 10), drop = t.rows.filter(r => rmax(r) < top / 10);
          hbar(el, groupedRows(t, keep, cmp, sec, S.doc), { labW: 230, rowH: 20 });
          if (drop.length) el.insertAdjacentHTML('beforeend', `<div class="foot">On another scale, not charted: ${drop.map(r => `${esc(r[0].t.replace(/\*\*|`/g, ''))} (${cmp.map(k => esc(r[k]?.t || '—')).join(' / ')})`).join('; ')}.</div>`);
        } else {
          $('.leg', card).innerHTML = '';
          const k = +m;
          const rows = t.rows.filter(r => r[k]?.v != null);
          hbar(el, rows.map(r => ({ label: r[0].t.replace(/\*\*|`/g, ''), value: r[k].v, text: r[k].a ? '≈' + fmtNum(r[k].v) : fmtNum(r[k].v), href: docHref(sec.id), tip: tipRows(r[0].t.replace(/\*\*|`/g, ''), [[t.head[k].replace(/\*\*|`/g, ''), r[k].t.replace(/\*\*/g, '')], ...(r[k].a ? [['charted', 'midpoint / approximate']] : [])]) })), { labW: 260, rowH: 22 });
        }
      };
      $$('.seg button', card).forEach(b => b.onclick = () => { $$('.seg button', card).forEach(x => x.classList.toggle('on', x === b)); draw(b.dataset.m); });
      draw(def);
    });
  }
  const fmtNum = v => Math.abs(v) >= 100 ? fmtInt(Math.round(v)) : Math.abs(v) >= 10 ? fmt(v, 1) : fmt(v, 2);
  const COLCLS = ['', 'alt', 'c3', 'c4', 'c5', 'c6', 'c7', 'c8', 'c9', 'c10'];
  const SPEC_TASKS = ['code', 'math', 'chat'];
  // columns that can share one axis: same unit, medians within 4x; null when fewer than two qualify
  function comparableCols(t) {
    const unit = k => {
      const h = t.head[k].toLowerCase(), cs = t.rows.map(r => (r[k]?.t || '').toLowerCase()).filter(c => c && c !== '-');
      const has = re => re.test(h) || cs.filter(c => re.test(c)).length * 2 > cs.length;
      if (has(/tok\/s/)) return 'tok/s';
      if (has(/%/)) return '%';
      if (has(/\bms\b/)) return 'ms';
      if (has(/\bslots?\b/)) return 'slots';
      if (cs.some(c => /\dx\b/.test(c))) return 'x';
      if (cs.some(c => /\d\s*s\b/.test(c))) return 's';
      return '';
    };
    const med = k => { const v = t.rows.map(r => r[k]?.v).filter(x => x != null).sort((a, b) => a - b); return v[v.length >> 1] || 0; };
    const groups = {};
    for (const k of t.numeric) (groups[unit(k)] ??= []).push(k);
    let best = null;
    for (const ks of Object.values(groups)) {
      const sorted = [...ks].sort((a, b) => med(a) - med(b));
      for (let i = 0; i < sorted.length; i++) {
        const run = sorted.filter(k => med(k) >= med(sorted[i]) && med(k) < Math.max(1e-9, med(sorted[i])) * 4);
        if (run.length >= 2 && (!best || run.length > best.length)) best = run;
      }
    }
    return best ? best.sort((a, b) => a - b).slice(0, 4) : null;
  }
  function legendFor(t, cols) {
    return `<div class="legend">${(cols || t.numeric).slice(0, 4).map((k, i) => `<span><i style="background:var(--s${i + 1})"></i>${esc(t.head[k].replace(/\*\*|`/g, ''))}</span>`).join('')}</div>`;
  }
  function groupedRows(t, rows, cols, sec, docSlug = D.m.strataoss?.doc) {
    const out = [];
    for (const r of rows) cols.slice(0, 4).forEach((k, i) => {
      const c = r[k];
      out.push({ label: i === 0 ? r[0].t.replace(/\*\*|`/g, '') : '', value: c?.v ?? null, text: c?.v == null ? '—' : (c.a ? '≈' : '') + fmtNum(c.v), cls: COLCLS[i], href: `/doc/${docSlug}/${sec.id}`,
        tip: tipRows(r[0].t.replace(/\*\*|`/g, ''), [[t.head[k].replace(/\*\*|`/g, ''), c ? c.t.replace(/\*\*/g, '') : '—']]) });
    });
    return out;
  }


  // ------------------------------------------------------------------ photon-scout (PHOTON, n-gram + MTP, multi-stream)
  function photonPage() {
    setTitle('PHOTON scout');
    const S = D.m.photon, P = projById('photon');
    if (!S) { app.innerHTML = `<div class="wrap"><div class="empty">photon-scout findings were not found at build time.</div></div>`; return; }
    const docHref = id => `/doc/${S.doc}/${id}`;
    const tab = (secRe, headRe) => {
      for (const sec of S.sections) if (secRe.test(sec.title)) for (const t of sec.tables) if (headRe.test(t.head.join('|'))) return { sec, t };
      return null;
    };
    const cellOf = (x, rowRe, colRe) => {
      if (!x) return null;
      const ci = x.t.head.findIndex((h, i) => i && colRe.test(h)), r = x.t.rows.find(r => rowRe.test(r[0].t.replace(/\*\*/g, '')));
      return ci >= 0 && r ? r[ci] : null;
    };
    const tv = c => c ? c.t.replace(/\*\*/g, '') : '—';
    const qa = tab(/Phase 2, A2/, /^arm\|correct/), abl = tab(/copy-back/, /^PHOTON variant/), sp = tab(/Phase 2, A2/, /PHOTON decode/);
    const b1 = tab(/Phase 4/, /^arm\|replay/), b2 = tab(/Phase 5/, /^streams/);
    const ph128 = cellOf(sp, /^128K/, /^PHOTON decode/), ll128 = cellOf(sp, /^128K/, /^llama\.cpp decode/);
    const ph8 = cellOf(sp, /^8K/, /^PHOTON decode/), ll8 = cellOf(sp, /^8K/, /^llama\.cpp decode/);
    const mtp = cellOf(b1, /^draft-mtp/, /^replay tok\/s/), mod = cellOf(b1, /^ngram-mod \+ MTP/, /^replay tok\/s/);
    const s4 = cellOf(b2, /^4$/, /^server \+ MTP/), s1 = cellOf(b2, /^1$/, /^server \+ MTP/);
    app.innerHTML = `<div class="wrap">
      <div class="page-h"><div class="eyebrow"><a href="/projects">Projects</a> / ${esc(P?.name || 'photon-scout')}</div><h1>PHOTON scout</h1>
      <p>Is Fujitsu's PHOTON hierarchical generation, through the community rebuild, worth anything on one Radeon AI PRO R9700? Measured on the rebuild's own Inkling2-mini sample against full context and llama.cpp on the same weights, then an ablation of where its answers come from. Two ideas for the llama.cpp fork that need no new weights were tested alongside: n-gram drafting stacked on MTP, replayed on real Qwen4 agent requests, and multi-stream decode. Every number below is parsed from <a href="/doc/${S.doc}">FINDINGS.md</a>; hover a bar for the cell as written, click for its section. ${P ? `<a href="${P.url}" target="_blank" rel="noopener">${GH} GitHub</a>` : ''}</p></div>
      <div class="tiles">
        <div class="tile"><div class="v">${tv(cellOf(qa, /^PHOTON/, /^correct/))}</div><div class="k">PHOTON, document Q&amp;A (~51K tokens)</div><div class="s">full context and llama.cpp: ${tv(cellOf(qa, /^llama/, /^correct/))}</div></div>
        <div class="tile"><div class="v">${tv(cellOf(abl, /^copy-back off/, /^correct/))}</div><div class="k">PHOTON with copy-back off</div><div class="s">summaries zeroed: ${tv(cellOf(abl, /^summaries zeroed/, /^correct/))}; the summaries carry nothing</div></div>
        <div class="tile"><div class="v">${tv(ph128)}<small>tok/s</small></div><div class="k">PHOTON decode at 128K</div><div class="s">llama.cpp ${tv(ll128)}; at 8K ${tv(ph8)} vs ${tv(ll8)}</div></div>
        <div class="tile"><div class="v">${mod ? fmt(mod.v, 1) : '—'}<small>tok/s</small></div><div class="k">ngram-mod + MTP, agent replay</div><div class="s">MTP alone ${mtp ? fmt(mtp.v, 1) : '—'}: no gain</div></div>
        <div class="tile"><div class="v">${tv(s4)}<small>tok/s</small></div><div class="k">4 streams, server + MTP</div><div class="s">1 stream ${tv(s1)}; fused kernels stop at 3 tokens</div></div>
      </div>
      <div class="section-h"><h2>The findings log, table by table</h2><a href="/doc/${S.doc}">Read FINDINGS.md →</a></div>
      <div id="p-tables"></div>
      ${footer()}</div>`;
    findingsTables($('#p-tables'), S, null);
  }
  // ------------------------------------------------------------------ dense-moe
  function denseMoePage() {
    setTitle('Dense to MoE');
    const M = D.m.densemoe || {};
    const P = projById('densemoe');
    if (!P || !M.quants) { app.innerHTML = `<div class="wrap"><div class="empty">dense-moe results were not found at build time.</div></div>`; return; }
    const q = M.quants.rows;
    const gg = q.filter(r => r.kind === 'gguf' && r.val);
    const iq4 = gg.find(r => r.variant === 'IQ4_XS');
    const runs = M.runs || [];
    const best = (re) => runs.filter(r => re.test(r.path)).flatMap(r => r.configs.map(c => ({ ...c, run: r }))).reduce((a, b) => !a || b.hm > a.hm ? b : a, null);
    const b9 = best(/dflash\/nine_/), b27 = best(/fast27b\/drafters/), bedit = best(/mtp_edit|dflash\/edit/);
    // full FFN kernels only: router-only rows time the gate alone
    const ffnK = k => !k.path.startsWith('router only');
    const kd = (M.kernel || []).filter(k => k.card === 'RX 9070 XT' && ffnK(k));
    const minBy = a => a.reduce((x, y) => !x || y.us < x.us ? y : x, null);
    const kDense = minBy(kd.filter(k => k.E === 1)), kTop2 = minBy(kd.filter(k => k.E === 8 && k.k === 2));
    const oracle6 = M.sparse?.rows?.['oracle E=8 k=6'];
    const g = f => `/files/dense-moe/experiments/results/${f}`;
    app.innerHTML = `<div class="wrap">
      <div class="page-h"><div class="eyebrow"><a href="/projects">Projects</a> / ${esc(P.name)}</div><h1>Dense to MoE: results</h1>
      <p>Can a dense Qwen3.5-9B be made sparse for faster local inference? Every chart here is parsed from the JSON and JSONL the experiment harnesses wrote under <a href="/files/dense-moe/experiments/results/">experiments/results/</a>. Quality is mean KL divergence against one llama.cpp BF16 reference on held-out text (25,500 scored tokens), so PyTorch sparse variants and GGUF quants share one scale. Write-ups: <a href="/doc/dense-moe-readme">README</a> · <a href="/doc/dense-moe-docs-conclusions">conclusions</a> · <a href="/doc/dense-moe-docs-findings">findings</a> · <a href="${P.url}" target="_blank" rel="noopener">${GH} GitHub</a></p></div>
      <div class="note"><b>Verdict:</b> training-free sparsification does not pay off. Even with a perfect router, an 8-expert top-6 MoE loses ${oracle6 ? oracle6.mean_kld.toFixed(3) : '0.12'} KLD, against ${iq4 ? iq4.val.mean_kld.toFixed(4) : '0.018'} for IQ4_XS; quantize until it fits and add a drafter instead.</div>
      <div class="tiles">
        <div class="tile"><div class="v">${kDense && kTop2 ? fmt(kDense.us / kTop2.us, 1) : '—'}<small>×</small></div><div class="k">Top-2-of-8 FFN kernel vs best dense</div><div class="s">${kDense && kTop2 ? `${fmtInt(Math.round(kTop2.us))} vs ${fmtInt(Math.round(kDense.us))} µs per layer, RX 9070 XT` : ''}</div></div>
        <div class="tile"><div class="v">${oracle6 ? oracle6.mean_kld.toFixed(3) : '—'}</div><div class="k">KLD, oracle MoE E=8 top-6</div><div class="s">IQ4_XS: ${iq4 ? iq4.val.mean_kld.toFixed(4) : '—'}</div></div>
        <div class="tile"><div class="v">${b9 ? fmt(b9.hm, 1) : '—'}<small>tok/s</small></div><div class="k">Fastest 9B decode</div><div class="s">${esc(b9 ? b9.label.split(' · ').slice(0, 2).join(' · ') + ' · ' + b9.run.card : '')}</div></div>
        <div class="tile"><div class="v">${b27 ? fmt(b27.hm, 1) : '—'}<small>tok/s</small></div><div class="k">Fastest 27B decode, one card</div><div class="s">${esc(b27 ? b27.label.split(' · ').slice(0, 2).join(' · ') : '')}</div></div>
        <div class="tile"><div class="v">${bedit ? fmtInt(Math.round(bedit.hm)) : '—'}<small>tok/s</small></div><div class="k">Editing with n-gram drafting</div><div class="s">${esc(bedit ? bedit.label.split(' · ').slice(0, 2).join(' · ') : '')}</div></div>
      </div>

      <div class="card"><h3>Quality against speed: Qwen3.5-9B GGUF quants</h3><p class="sub">x: mean KLD vs BF16 (log; left is better). y: decode tok/s on the RX 9070 XT (llama-bench tg128), plain and with the MTP head.</p>
        <div class="legend"><span><i style="background:var(--s1)"></i>plain decode</span><span><i style="background:var(--s2)"></i>with MTP</span></div><div id="d-front"></div>
        <div class="foot">Source: <a href="${g('gguf/summary.json')}">gguf/summary.json</a>. Sparse variants have no llama.cpp speed: they are on the next chart.</div></div>

      <div class="grid2" style="margin-top:16px">
        <div class="card"><h3>Every variant on one quality scale</h3><p class="sub">Mean KLD vs llama.cpp BF16 (log). Orange: PyTorch sparse FFNs (oracle MoE and per-neuron).</p><div id="d-kld"></div><div class="foot"><a href="${g('gguf/sparse_kld_val.json')}">sparse_kld_val.json</a> · <a href="${g('gguf/summary.json')}">summary.json</a></div></div>
        <div class="card"><h3>Oracle conversion sweep</h3><p class="sub">KL vs the PyTorch dense model, k-means-contribution experts. Oracle = perfect router; static = fixed experts per layer.</p><div id="d-oracle"></div><div class="foot"><a href="${g('oracle_e2e.json')}">oracle_e2e.json</a> · hover for top-1 agreement and PPL</div></div>
      </div>

      <div class="grid2" style="margin-top:16px">
        <div class="card"><h3>Phase 3: fine-grained neuron sparsity</h3><p class="sub">Deja Vu / TEAL / CATS / WINA-style masks; B = neurons per block, keep = share kept. Mean KLD vs BF16 (log).</p><div id="d-p3"></div><div class="foot"><a href="${g('phase3/e2e_kld_val.json')}">phase3/e2e_kld_val.json</a> · <a href="/doc/dense-moe-docs-phase3-findings">phase3 findings</a></div></div>
        <div class="card"><h3>Triton FFN kernels, per layer at batch 1</h3><p class="sub">Median µs per full FFN layer (router included), HIP graph mode. E experts, top-k active; orange = dense. Lower is faster.</p>
          <div class="filters"><div class="seg" id="kc"><button data-c="RX 9070 XT" class="on">RX 9070 XT</button><button data-c="R9700">R9700</button></div></div><div id="d-kern"></div><div class="foot"><a href="${g('')}">kernel_latency_*.json</a></div></div>
      </div>

      <div class="card" style="margin-top:16px"><h3>Running partly in RAM (RX 9070 XT, 8 threads)</h3><p class="sub">Decode tok/s by VRAM budget. "layers" offloads whole layers; "ffn" keeps attention on the GPU and moves FFN weights to RAM.</p>
        <div class="filters"><select id="om"></select></div><div class="legend"><span><i style="background:var(--s1)"></i>layers</span><span><i style="background:var(--s2)"></i>ffn</span></div><div id="d-off"></div><div class="foot"><a href="/doc/dense-moe-docs-offload">offload.md</a> · <a href="${g('offload/')}">offload/</a></div></div>

      ${M.depth ? `<div class="card" style="margin-top:16px"><h3>Decode at context depth: Qwen3.8-27B UD-Q6_K, R9700</h3><p class="sub">Prompts of 2K to 120K tokens of C++ source, then 256 generated tokens (mean of two tasks, temperature 0), llama.cpp b12164. A target evaluation is one pass of the 27B: one token for plain decoding, one verify step for MTP. Hover for acceptance and prefill; runs with the MMVQ patch are in the write-up.</p>
        <div class="filters"><div class="seg" id="dpm"><button data-m="tg" class="on">tok/s</button><button data-m="ms">ms per target evaluation</button></div></div>
        <div class="legend">${M.depth.configs.filter(c => !c.patched).map((c, i) => `<span><i style="background:var(--s${i % 4 + 1})"></i>${esc(c.label)}</span>`).join('')}</div><div id="d-depth"></div>
        <div class="foot"><a href="/doc/dense-moe-docs-depth">depth.md</a> · Source: <a href="/files/${esc(M.depth.path)}">${esc(M.depth.path.replace('dense-moe/', ''))}</a></div></div>` : ''}

      ${M.chaintune ? `<div class="card" style="margin-top:16px"><h3>Chain-tuning the 27B's MTP head: held-out draft acceptance</h3><p class="sub">Qwen3.8-27B's MTP block trained on chained draft steps (each step reads its own previous output) with 3,571 of the model's own answers; 236 held-out answers. Expected acceptance at each draft position = the target's probability of the head's top token. Both training runs were stopped once every kind of text had lost acceptance.</p>
        <div class="filters"><select id="ctk">${M.chaintune.kinds.map(k => `<option value="${k}">${k === 'all' ? 'all six kinds' : esc(k)}</option>`).join('')}</select></div>
        <div class="legend">${M.chaintune.series.map((c, i) => `<span><i style="background:var(--s${i + 1})"></i>${esc(c.name)}</span>`).join('')}</div><div id="d-ct"></div>
        <div class="foot"><a href="/doc/dense-moe-docs-mtp-chaintune">mtp_chaintune.md</a> · Source: <a href="/files/${esc(M.chaintune.path)}">${esc(M.chaintune.path.replace('dense-moe/', ''))}</a></div></div>` : ''}

      ${M.tree ? `<div class="card" style="margin-top:16px"><h3>Draft trees vs the chain: predicted decode speed of the 27B</h3><p class="sub">Best chain and best tree from the MTP head for each kind of text (depth 1-6, up to 32 nodes). Accepted tokens are exact, from 126,338 held-out answer positions; step time = measured verify time for 1 + nodes tokens at 2K context + ${M.tree.t_draft} ms per draft level. Upper bound for trees: no tree mask or per-node DeltaNet state counted.</p>
        <div class="filters"><select id="trs">${M.tree.setups.map((x, i) => `<option value="${i}">${esc(x.name)}</option>`).join('')}</select></div>
        <div class="legend"><span><i style="background:var(--s1)"></i>best chain</span><span><i style="background:var(--s2)"></i>best tree</span></div><div id="d-tree"></div>
        <div class="foot"><a href="/doc/dense-moe-docs-mtp-tree">mtp_tree.md</a> · Source: <a href="/files/${esc(M.tree.path)}">${esc(M.tree.path.replace('dense-moe/', ''))}</a></div></div>` : ''}

      ${M.sparse ? `<div class="card" style="margin-top:16px"><h3>Sparse attention at long context: Qwen3.8-27B, KLD against full attention</h3><p class="sub">Each of the 16 attention layers attends to B cache rows per query, 16 sinks and 64 recent rows included; the 48 DeltaNet layers are unchanged. Exact top-k picks rows by the true attention scores, Quest by page bounds, StreamingLLM keeps the sinks and the latest rows. Mean KLD over 5 natural questions per length (code, prose, agent), each dense answer teacher-forced; BF16 on an H200. ${M.sparse.q8 ? 'Dashed: a q8_0 KV cache measured in this same test (run 2), about the bf16 floor; UD-Q6_K and IQ4_XS weights as measured in llama.cpp on other text.' : 'Dashed: yardsticks measured in llama.cpp on other text.'} Needle probes stayed identical under exact selection at every budget.</p>
        <div class="filters"><div class="seg" id="spL">${M.sparse.lengths.map((L, i) => `<button data-l="${L}" class="${i === M.sparse.lengths.length - 1 ? 'on' : ''}">${L / 1000}K</button>`).join('')}</div><select id="spK"><option value="all">all kinds</option><option value="code">code</option><option value="prose">prose</option><option value="agent">agent</option></select></div>
        <div class="legend">${M.sparse.series.map(x => `<span><i style="background:var(--s${x.c})"></i>${esc(x.name)}</span>`).join('')}</div><div id="d-sp"></div>
        <div class="foot"><a href="/doc/dense-moe-docs-sparse-attention">sparse_attention.md</a> · Source: <a href="/files/${esc(M.sparse.path)}">${esc(M.sparse.path.replace('dense-moe/', ''))}</a></div></div>
      <div class="card" style="margin-top:16px"><h3>Sparse attention, one layer at a time (120K)</h3><p class="sub">KLD with only this layer at exact top-512 per query, the other 15 full; kind of text from the selector above. ${M.sparse.q8 ? (q => `Each layer alone costs ${fmt(Math.min(...M.sparse.layers.map(r => r.by.all)) / q, 0)}-${fmt(Math.max(...M.sparse.layers.map(r => r.by.all)) / q, 0)}x what a q8_0 KV cache costs in all 16 layers at once (${q.toFixed(4)}, measured the same way)`)(M.sparse.q8[String(M.sparse.lengths[M.sparse.lengths.length - 1])].all) : `Each layer alone costs about what a q8_0 KV cache costs (${M.sparse.refs[0].y.toFixed(4)}) or more`}, and the costs add up: the 16 sum to ${M.sparse.layers.reduce((a, r) => a + r.by.all, 0).toFixed(4)}, against ${M.sparse.all512.toFixed(4)} with all 16 sparse at once. The early layers spread their attention the most and cost the least.</p>
        <div id="d-spl"></div><div class="foot"><a href="/doc/dense-moe-docs-sparse-attention">sparse_attention.md</a></div></div>
      ${M.sparse.tail ? `<div class="card" style="margin-top:16px"><h3>Estimating the dropped tail: KLD against bytes read (Qwen3.8-27B)</h3><p class="sub">Run 2 keeps the top rows per KV head and estimates the rest of the attention instead of dropping it, then compares with q8_0 and q4_0 KV caches measured the same way. x: bytes one query reads per attention layer, as a share of an f16 cache. Exact top-k is taken as given, so its selector's cost is not counted; "q4_0 everywhere" ranks rows with a q4_0 copy of K, which is counted. Labels give the rows kept. Mean KLD over 5 natural questions per length; dashed: q8_0 KV. Tails from page sums stay at 3-4x q8_0 at 120K; only q4_0 with the top rows read exactly matches it.</p>
        <div class="filters"><div class="seg" id="stL">${M.sparse.lengths.map((L, i) => `<button data-l="${L}" class="${i === M.sparse.lengths.length - 1 ? 'on' : ''}">${L / 1000}K</button>`).join('')}</div><select id="stK"><option value="all">all kinds</option><option value="code">code</option><option value="prose">prose</option><option value="agent">agent</option></select></div>
        <div class="legend">${M.sparse.tail.series.map(x => `<span><i style="background:var(--${x.cls})"></i>${esc(x.name)}</span>`).join('')}</div><div id="d-st"></div>
        <div class="foot"><a href="/doc/dense-moe-docs-sparse-attention">sparse_attention.md</a> · Source: <a href="/files/${esc(M.sparse.tail.path)}">${esc(M.sparse.tail.path.replace('dense-moe/', ''))}</a></div></div>` : ''}` : ''}

      <div class="section-h"><h2>Speed runs</h2><a href="/doc/dense-moe-docs-mtp-tuning">MTP tuning write-up →</a></div>
      <div class="card"><p class="sub">Each bar is one llama-server configuration: harmonic mean of decode tok/s over the prompts (6 domains unless the run says otherwise), temperature 0 unless marked. Faded: no drafter. Hover for per-domain speed and draft acceptance.</p>
        <div class="filters"><select id="rs">${runs.map((r, i) => `<option value="${i}">${esc(r.title)} · ${esc(r.card)} (${r.configs.length})</option>`).join('')}</select><input type="search" id="rq" placeholder="Filter configs (e.g. dflash, IQ4_XS, n=3)…"><span class="count" id="rc"></span></div>
        <div id="d-runs"></div><div class="foot" id="rsrc"></div></div>
      ${footer()}</div>`;

    // frontier
    scatter($('#d-front'), [
      { name: 'plain', cls: 's1', line: true, pts: gg.filter(r => r.bench_9070xt).map(r => ({ x: r.val.mean_kld, y: r.bench_9070xt.tg128, label: r.variant, tip: tipRows(r.variant + ', plain', [['KLD', r.val.mean_kld.toFixed(4)], ['tok/s', fmt(r.bench_9070xt.tg128, 1)], ['prefill 512', fmtInt(Math.round(r.bench_9070xt.pp512))], ['size', r.bench_9070xt.size_gib + ' GiB'], ['same top token', (r.val.same_top * 100).toFixed(1) + '%']]) })) },
      { name: 'mtp', cls: 's2', line: true, pts: gg.filter(r => r.mtp_9070xt?.['draft-mtp']).map(r => ({ x: r.val.mean_kld, y: r.mtp_9070xt['draft-mtp'].tg, label: '', tip: tipRows(r.variant + ' + MTP', [['KLD', r.val.mean_kld.toFixed(4)], ['tok/s', fmt(r.mtp_9070xt['draft-mtp'].tg, 1)], ['draft acceptance', Math.round(r.mtp_9070xt['draft-mtp'].accept * 100) + '%']]) })) },
    ], { xlab: 'mean KLD vs BF16 (log)', ylab: 'decode tok/s', h: 340 });

    // all variants KLD
    const allk = q.filter(r => r.val && r.variant !== 'BF16').map(r => ({ ...r, k: r.val.mean_kld })).sort((a, b) => a.k - b.k);
    hbar($('#d-kld'), allk.map(r => ({ label: r.variant, value: r.k, text: r.k.toFixed(4), cls: r.kind === 'torch' ? 'alt' : '', tip: tipRows(r.variant, [['kind', r.kind === 'torch' ? 'PyTorch sparse' : 'llama.cpp GGUF'], ['mean KLD', r.k.toFixed(5)], ['99th pct', r.val.kld_p99?.toFixed(4)], ['same top token', r.val.same_top != null ? (r.val.same_top * 100).toFixed(1) + '%' : null]]) })), { log: true, labW: 150, tickFmt: v => String(v) });

    // oracle sweep
    const orows = Object.entries(M.oracle?.rows || {}).filter(([k]) => k !== 'dense').map(([k, v]) => ({ k, ...v })).sort((a, b) => a.kl - b.kl);
    hbar($('#d-oracle'), orows.map(r => ({ label: r.k, value: r.kl, text: r.kl.toFixed(3), cls: r.k.startsWith('static') ? 'alt' : '', tip: tipRows(r.k, [['KL vs dense', r.kl.toFixed(4)], ['top-1 agreement', (r.top1_agree * 100).toFixed(1) + '%'], ['PPL', fmt(r.ppl, 2)]]) })), { log: true, labW: 150, tickFmt: v => String(v) });

    // phase 3
    const p3 = Object.entries(M.phase3?.rows || {}).filter(([k]) => !k.startsWith('torch dense')).map(([k, v]) => ({ k, ...v })).sort((a, b) => a.mean_kld - b.mean_kld);
    hbar($('#d-p3'), p3.map(r => ({ label: r.k.replace(/ x_keep=[\d.]+ xB=\d+/, ''), value: r.mean_kld, text: r.mean_kld.toFixed(4), dim: r.mean_kld > (iq4?.val.mean_kld || 1), tip: tipRows(r.k, [['mean KLD', r.mean_kld.toFixed(5)], ['99th pct', r.kld_p99?.toFixed(4)], ['same top token', (r.same_top * 100).toFixed(1) + '%'], ['vs IQ4_XS', iq4 ? fmt(r.mean_kld / iq4.val.mean_kld, 2) + '×' : null]]) })), { log: true, labW: 200, rowH: 21, tickFmt: v => String(v) });
    $('#d-p3').insertAdjacentHTML('afterend', `<div class="foot">Faded: worse than IQ4_XS (${iq4 ? iq4.val.mean_kld.toFixed(4) : ''}).</div>`);

    // kernels
    const drawKern = card => {
      const el = freshChart('#d-kern');
      const ks = (M.kernel || []).filter(k => k.card === card && k.graph && ffnK(k)).sort((a, b) => a.us - b.us);
      hbar(el, ks.map(k => ({ label: `${k.path.replace(' [graph]', '')}${k.E > 1 ? ` E=${k.E} k=${k.k}` : ''}`, value: k.us, text: fmtInt(Math.round(k.us)) + ' µs', cls: k.E === 1 ? 'alt' : '', href: '/files/' + k.src, tip: tipRows(k.path, [['experts', k.E > 1 ? `top-${k.k} of ${k.E}` : 'dense'], ['µs per layer', fmt(k.us, 1)], ['effective bandwidth', k.gbps ? k.gbps + ' GB/s' : null]]) })), { labW: 300, rowH: 20 });
    };
    $$('#kc button').forEach(b => b.onclick = () => { $$('#kc button').forEach(x => x.classList.toggle('on', x === b)); drawKern(b.dataset.c); });
    drawKern('RX 9070 XT');

    // offload
    const om = [...new Set((M.offload || []).map(o => o.model))];
    $('#om').innerHTML = om.map(m => `<option>${esc(m)}</option>`).join('');
    const drawOff = () => {
      const el = freshChart('#d-off'), m = $('#om').value;
      const rows = (M.offload || []).filter(o => o.model === m).sort((a, b) => a.budget - b.budget || a.strategy.localeCompare(b.strategy));
      hbar(el, rows.map(o => ({ label: `${o.budget} GiB · ${o.strategy}`, value: o.tg, cls: o.strategy === 'ffn' ? 'alt' : '', href: '/files/' + o.src, tip: tipRows(`${m}, ${o.budget} GiB VRAM`, [['strategy', o.strategy], ['decode', fmt(o.tg, 2) + ' tok/s'], ['prefill 512', fmt(o.pp, 0) + ' tok/s'], ['read from RAM / token', o.ram_gib + ' GiB']]) })), { labW: 140 });
    };
    $('#om').onchange = drawOff; drawOff();

    // depth
    if (M.depth) {
      const drawDepth = m => {
        const el = freshChart('#d-depth');
        scatter(el, M.depth.configs.filter(c => !c.patched).map((c, i) => ({ name: c.label, cls: 's' + (i % 4 + 1), line: true, pts: c.pts.map((p, j) => ({ x: p.depth, y: p[m], label: j === c.pts.length - 1 ? (m === 'tg' ? fmt(p.tg, 1) : fmt(p.ms, 0)) : '',
          tip: tipRows(`${c.label}, ${fmtInt(p.depth)} tokens deep`, [['decode', fmt(p.tg, 1) + ' tok/s'], ['per target evaluation', fmt(p.ms, 1) + ' ms'], ['tokens per evaluation', c.spec === 'none' ? null : fmt(p.tps, 2)], ['prefill over this range', fmtInt(p.pp) + ' tok/s'], ['peak VRAM', fmt(c.vram / 1024, 1) + ' GiB']]) })) })),
          { xlin: true, xfmt: v => v ? Math.round(v / 1000) + 'K' : '0', xlab: 'context depth (tokens)', ylab: m === 'tg' ? 'decode tok/s' : 'ms per target evaluation', h: 340, title: 'Decode at context depth' });
      };
      $$('#dpm button').forEach(b => b.onclick = () => { $$('#dpm button').forEach(x => x.classList.toggle('on', x === b)); drawDepth(b.dataset.m); });
      drawDepth('tg');
    }

    // MTP chain-tune
    if (M.chaintune) {
      const drawCt = () => {
        const el = freshChart('#d-ct'), k = $('#ctk').value;
        scatter(el, M.chaintune.series.map((c, i) => ({ name: c.name, cls: 's' + (i + 1), line: true, pts: c.by[k].map((v, j) => ({ x: j + 1, y: 100 * v, label: i === 0 ? fmt(100 * v, 1) : '',
          tip: tipRows(`${c.name}, draft position ${j + 1}`, [['expected acceptance', fmt(100 * v, 1) + '%'], ['vs stock', i ? (v >= M.chaintune.series[0].by[k][j] ? '+' : '') + fmt(100 * (v - M.chaintune.series[0].by[k][j]), 1) + ' points' : null], ['held-out soft CE (all kinds)', k === 'all' && c.ce ? fmt(c.ce[j], 3) : null]]) })) })),
          { xlin: true, xfmt: v => Number.isInteger(v) ? String(v) : '', xlab: 'draft position', ylab: 'expected acceptance %', ymin: Math.floor(Math.min(...M.chaintune.series.flatMap(c => c.by[k])) * 10) * 10 - 5, ymax: 100, h: 320, title: 'MTP chain-tune' });
      };
      $('#ctk').onchange = drawCt; drawCt();
    }

    // draft trees
    if (M.tree) {
      const drawTree = () => {
        const el = freshChart('#d-tree'), su = M.tree.setups[+$('#trs').value];
        hbar(el, su.kinds.flatMap(k => [
          { label: k.kind === 'all' ? 'all six kinds' : k.kind, value: k.best_chain.tok_s, text: fmt(k.best_chain.tok_s, 1),
            tip: tipRows(`${k.kind}: best chain`, [['predicted', fmt(k.best_chain.tok_s, 1) + ' tok/s'], ['depth', k.best_chain.depth], ['tokens per step', fmt(k.best_chain.tok_step, 2)], ['step', fmt(k.best_chain.ms, 1) + ' ms']]) },
          { label: '', value: k.best_tree.tok_s, cls: 'alt', text: `${fmt(k.best_tree.tok_s, 1)} (${k.gain >= 0 ? '+' : ''}${fmt(100 * k.gain, 1)}%)`,
            tip: tipRows(`${k.kind}: best tree`, [['predicted', fmt(k.best_tree.tok_s, 1) + ' tok/s'], ['depth', k.best_tree.depth], ['nodes', k.best_tree.nodes], ['tokens per step', fmt(k.best_tree.tok_step, 2)], ['step', fmt(k.best_tree.ms, 1) + ' ms'], ['vs chain', (k.gain >= 0 ? '+' : '') + fmt(100 * k.gain, 1) + '%']]) }]), { labW: 130, rowH: 18 });
      };
      $('#trs').onchange = drawTree; drawTree();
    }

    // sparse attention
    if (M.sparse) {
      // q8_0 KV: measured in the same harness (run 2) per length and kind when published, else llama.cpp's wikitext figure
      const S = M.sparse, top = String(S.lengths[S.lengths.length - 1]);
      const q8 = (L, k) => S.q8?.[L]?.[k] ?? S.refs[0].y;
      const drawSp = () => {
        const el = freshChart('#d-sp'), L = $('#spL .on').dataset.l, k = $('#spK').value;
        scatter(el, S.series.map(x => ({ name: x.name, cls: 's' + x.c, line: true, pts: x.pts.filter(p => p.by[L] && p.by[L][k] > 0).map(p => ({ x: p.b, y: p.by[L][k],
          tip: tipRows(`${x.name}: ${fmtInt(p.b)} rows, ${L / 1000}K`, [['mean KLD', p.by[L][k].toFixed(4)], ['vs q8_0 KV', fmt(p.by[L][k] / q8(L, k), 1) + '×'], ['top-1 agreement', k === 'all' ? fmt(100 * p.top1[L], 1) + '%' : null],
            ['attention mass kept', L == S.lengths[S.lengths.length - 1] && p.kept != null ? fmt(100 * p.kept, 0) + '%' : null], ['probe answers unchanged', p.probes[L] != null ? fmt(100 * p.probes[L], 0) + '%' : null]]) })) })),
          { xticks: [256, 512, 1024, 2048, 4096, 8192], xfmt: v => fmtInt(v), xlab: 'cache rows kept per query in each attention layer', ylab: 'mean KLD vs full attention (log)', ylog: true, h: 340,
            hlines: (S.q8 ? [{ y: q8(L, k), label: 'q8_0 KV' }, ...S.refs.slice(1)] : [{ y: S.floor[L][k], label: 'bf16 floor' }, ...S.refs]).filter(h => h.y > 0), title: 'Sparse attention KLD' });
      };
      const drawSpl = () => {
        const el = freshChart('#d-spl'), k = $('#spK').value;
        hbar(el, S.layers.map(r => ({ label: 'layer ' + r.layer, value: r.by[k], text: r.by[k].toFixed(4),
          tip: tipRows(`Layer ${r.layer} alone at top-512, 120K`, [['mean KLD', r.by[k].toFixed(4)], ['vs q8_0 KV', fmt(r.by[k] / q8(top, k), 1) + '×'], ['attention mass in its top 512', r.mass != null ? fmt(100 * r.mass, 1) + '%' : null],
            ['KLD per unit of dropped mass', r.mass != null && k === 'all' ? (r.by[k] / (1 - r.mass)).toFixed(4) : null]]) })), { labW: 80, rowH: 19, dec: 4, tickFmt: v => v ? v.toFixed(4) : '0' });
      };
      $$('#spL button').forEach(b => b.onclick = () => { $$('#spL button').forEach(x => x.classList.toggle('on', x === b)); drawSp(); });
      $('#spK').onchange = () => { drawSp(); drawSpl(); };
      drawSp(); drawSpl();
      if (S.tail) {
        const drawSt = () => {
          const el = freshChart('#d-st'), L = $('#stL .on').dataset.l, k = $('#stK').value, qq = S.q8?.[L]?.[k];
          scatter(el, S.tail.series.map(x => ({ name: x.name, cls: x.cls, line: x.line, pts: x.pts.filter(p => p.by[L] && p.by[L][k] > 0 && p.read[L] != null).map(p => ({ x: p.read[L], y: p.by[L][k], label: p.label, lpos: p.lpos,
            tip: tipRows(`${x.name}${p.b ? `, ${fmtInt(p.b)} rows` : ` (${p.label})`}, ${L / 1000}K`, [['mean KLD', p.by[L][k].toFixed(5)], ['vs q8_0 KV', qq ? fmt(p.by[L][k] / qq, 1) + '×' : null],
              ['bytes read, share of f16', fmt(100 * p.read[L], 1) + '%'], ['selector', p.sel], ['top-1 agreement', k === 'all' && p.top1[L] != null ? fmt(100 * p.top1[L], 1) + '%' : null],
              ['tail mass, estimated / true', p.ratio[L] != null ? fmt(p.ratio[L], 2) : null], ['probe answers unchanged', p.probes[L] != null ? fmt(100 * p.probes[L], 0) + '%' : null]]) })) })),
            { xticks: [0.01, 0.02, 0.05, 0.1, 0.2, 0.5], xfmt: v => fmt(100 * v, 0) + '%', xlab: 'bytes one query reads per attention layer, share of an f16 cache (log)', ylab: 'mean KLD vs full attention (log)', ylog: true, h: 360,
              hlines: qq ? [{ y: qq, label: '' }] : [], title: 'Tail estimates: KLD against bytes read' });
        };
        $$('#stL button').forEach(b => b.onclick = () => { $$('#stL button').forEach(x => x.classList.toggle('on', x === b)); drawSt(); });
        $('#stK').onchange = drawSt;
        drawSt();
      }
    }

    // speed runs
    const drawRuns = () => {
      const r = runs[+$('#rs').value]; if (!r) return;
      const qq = $('#rq').value.toLowerCase();
      const cs = r.configs.filter(c => !qq || c.label.toLowerCase().includes(qq)).sort((a, b) => b.hm - a.hm);
      $('#rc').textContent = `${cs.length} configs`;
      $('#rsrc').innerHTML = `Source: <a href="/files/${esc(r.path)}">${esc(r.path.replace('dense-moe/', ''))}</a>`;
      const el = freshChart('#d-runs');
      hbar(el, cs.map(c => ({ label: c.label, value: c.hm, dim: c.spec === 'none', tip: tipRows(c.label, [['harmonic mean', fmt(c.hm, 1) + ' tok/s'], ['generations', c.n], ['draft acceptance', c.accept != null ? c.accept + '%' : null], ...Object.entries(c.prompts).map(([k, v]) => [k, fmt(v, 1) + ' tok/s'])]) })), { labW: Math.min(420, el.clientWidth * 0.55), rowH: 21 });
    };
    $('#rs').onchange = drawRuns; $('#rq').oninput = drawRuns; drawRuns();
  }

  // ------------------------------------------------------------------ arc b580
  function agentPage() {
    setTitle('Agentic coding');
    const ALL = D.m.agent || [];
    // par_eval.py runs (several agents on one server) are a speed test, not another model: shown in their own card
    const isConc = a => /-tensor-w\d+$/.test(a.label);
    const isConcQ4 = a => a.label === 'qwen4-35B-A3B-q6-w4';
    // thinking on: a rerun of the 8 tasks DeepSeek or Qwen4 failed at least once with thinking off, so their pass rates
    // sit next to the same models on the same 8 tasks, never next to the 63-run scores
    const isThink = a => /-think$/.test(a.label);
    const THINK = [['qwen4-35B-A3B-iq6r-think', 'qwen4-35B-A3B-q6', 'Qwen4-35B-A3B'],
      ['qwen4-35B-A3B-iq6r-fast-think', null, 'Qwen4, quicker setup'],
      ['huihui-qwen4-35B-A3B-iq6r-fast-think', null, 'Qwen4 abliterated'],
      ['mistral5-nano-iq8r-think', null, 'Mistral 5 Nano'],
      ['mistral5-nano-iq8r-g128-think', null, 'Mistral 5 Nano, faster setup'],
      ['deepseek-v41-1214-rad-think', 'deepseek-v41-1214-rad', 'DeepSeek 1214'],
      ['cascade3-30B-A3B-iq6r-think', null, 'Cascade 3'],
      ['huihui-glimmer-1.5-iq4r-think', null, 'Glimmer 1.5 abliterated', 'three runs at a time'],   // its time a run does not compare
      ['glimmer-1.5-uncensored-iq4r-think', null, 'Glimmer 1.5 Uncensored'],
      ['neutrino-2-think', 'neutrino-2', 'Neutrino-2 (4.8 GB)']]
      .map(([on, off, name, untimed]) => ({ name, untimed, on: ALL.find(a => a.label === on), off: ALL.find(a => a.label === off) })).filter(m => m.on);
    const TT = THINK.length ? Object.keys(THINK[0].on.tasks).sort() : [];
    const sub8 = a => TT.reduce((n, t) => [n[0] + (a.tasks[t]?.pass ?? 0), n[1] + (a.tasks[t]?.n ?? 0)], [0, 0]);
    const A = ALL.filter(a => !isConc(a) && !isConcQ4(a) && !isThink(a));
    const CONC = [ALL.find(a => a.label === 'qwen3.8-27B-q6'), ...ALL.filter(isConc).sort((a, b) => a.workers - b.workers),
      ALL.find(a => a.label === 'qwen4-35B-A3B-q6'), ALL.find(isConcQ4)].filter(Boolean);
    const concName = a => a.label.startsWith('qwen4') ? `Qwen4, ${a.workers} agent${a.workers > 1 ? 's' : ''}`
      : isConc(a) ? `Qwen3.8, tensor split, ${a.workers} agent${a.workers > 1 ? 's' : ''}` : 'Qwen3.8, layer split, 1 agent';
    const NAMES = {
      'deepseek-v41-1214-rad': 'DeepSeek 1214 1.83b', 'qwen4-35B-A3B-iq6r-fast': 'Qwen4-35B-A3B on Radiance', 'agnes-3.1-flash-iq6r': 'Agnes 3.1 Flash',
      'yasakani-qwen4-maxq-hip-t1': 'Qwen4 YASAKANI HIP, temp 1.0', 'qwen4-35B-A3B-q6': 'Qwen4-35B-A3B UD-Q6_K_XL',
      'yasakani-qwen4-maxq-hip': 'Qwen4 YASAKANI HIP, greedy', 'yasakani-qwen3.8-27B-maxq-hip': 'Qwen3.8 YASAKANI max-quality', 'qwen4-35B-A3B-q6-stoprule': 'Qwen4-35B-A3B + stop-rule prompt',
      'inkling-2-mini-q8': 'Inkling-2-Mini UD-Q8_K_XL', 'neutrino-2': 'Neutrino-2 (4.8 GB)', 'huihui-qwen3.8-27B-q6': 'Huihui-Qwen3.8-27B UD-Q6_K_XL', 'qwen3.8-27B-q6': 'Qwen3.8-27B UD-Q6_K (stock)',
      'inkling-2-mini-q8-b256': 'Inkling-2-Mini, think capped at 256', 'qwen3.5-27B-uncensored-q6': 'Qwen3.5-27B Uncensored Q6_K', 'qwen3.5-9B-uncensored-q8': 'Qwen3.5-9B Uncensored Q8_0',
    };
    const name = a => NAMES[a.label] || a.label;
    const order = Object.keys(NAMES);
    const L = [...A].sort((a, b) => (order.indexOf(a.label) + 1 || 99) - (order.indexOf(b.label) + 1 || 99));
    // prompt variants (same model, a changed system prompt) are charted but are not a model: no tile, not "Best"
    const isVariant = a => /-stoprule$/.test(a.label);
    const full = L.filter(a => a.repeats >= 3 && !isVariant(a)), part = L.filter(a => a.repeats < 3);
    const KIND = { synthetic: 'synthetic', click: 'click', tomlkit: 'tomlkit', sqlparse: 'sqlparse', markdown: 'Python-Markdown' };
    const kinds = Object.assign({}, ...L.map(a => a.kinds));
    const tasks = Object.keys(kinds).sort((a, b) => (kinds[a] === 'synthetic' ? 0 : 1) - (kinds[b] === 'synthetic' ? 0 : 1) || a.localeCompare(b));
    const doc = docBySlug('agent-eval');
    const pct = a => 100 * a.pass / a.runs;
    // a partial run is shown next to what the full runs scored on the same task/repeat pairs
    const same = (a, b) => { const k = new Set(a.keys.map(x => x[0] + '#' + x[1])); return b.keys.filter(x => k.has(x[0] + '#' + x[1])).reduce((n, x) => n + x[2], 0); };
    const tile = a => `<div class="tile"><div class="v">${a.pass}<small>/${a.runs}</small></div><div class="k">${esc(name(a))}</div><div class="s">${fmt(pct(a), 0)}% of runs pass · ${a.fc} false claims</div></div>`;
    const heat = (k, n) => { if (!n) return `<td class="c">—</td>`; const lv = Math.round(6 * k / n); return `<td class="c l${lv}" title="${k} of ${n} runs pass">${k}/${n}</td>`; };
    app.innerHTML = `<div class="wrap">
      <div class="page-h"><div class="eyebrow">agent-eval · ${esc(full.map(a => a.date).sort().pop() || '')}</div><h1>Agentic coding: real bugs, hidden tests</h1>
      <p>Each model gets a repo it has never seen and a bug report, in one small tool loop (<span class="mono">bash</span>, <span class="mono">read_file</span>, <span class="mono">write_file</span>, <span class="mono">edit_file</span>, <span class="mono">finish</span>) with every command sandboxed and no network. Hidden tests decide whether the work is done. 21 tasks: 10 synthetic repos and 11 real fixes from click, tomlkit, sqlparse and Python-Markdown; 3 repeats; thinking off (Inkling-2-Mini keeps a short think on every turn, which its template cannot turn off). A <b>false claim</b> is <span class="mono">finish("done")</span> with the hidden tests failing. Write-up: ${doc ? `<a href="/doc/agent-eval">agent-eval.md</a>` : 'agent-eval.md'} · harness, tasks and transcripts: <a href="/files/benchmarks/agent-eval/">agent-eval/</a>.</p></div>
      <div class="tiles">${full.map(tile).join('')}</div>
      <div class="grid2">
        <div class="card"><h3>Runs that pass</h3><p class="sub">Percent of runs whose hidden tests pass. Partial runs are faded; hover for the full-run models on the same tasks.</p><div id="g-pass"></div></div>
        <div class="card"><h3>How runs end without passing</h3><p class="sub">Per model: false claims (said done, tests fail) and runs that hit the turn limit.</p><div id="g-fail"></div></div>
      </div>
      ${THINK.length ? `<div class="section-h"><h2>Thinking on: the eight hardest tasks</h2></div>
      <p class="sub" style="color:var(--ink-2);margin:-6px 0 12px">The scores above are with thinking off. These are the 8 tasks that DeepSeek or Qwen4 failed at least once that way, run three times each with thinking on at high effort. They cannot be compared with the 63-run scores.</p>
      <div class="grid2">
        <div class="card"><h3>Runs that pass</h3><p class="sub">Out of 24. Faded: the same model on the same tasks with thinking off (Mistral 5 Nano, Cascade 3, both Glimmers and the abliterated Qwen4 were not run that way).</p><div id="g-think"></div></div>
        <div class="card"><h3>Time per run, thinking on</h3><p class="sub">Average minutes from the bug report to the last turn, tool calls included.${THINK.filter(m => m.untimed).map(m => ` Not shown: ${esc(m.name)}, which was tested ${esc(m.untimed)}.`).join('')}</p><div id="g-thinkt"></div></div>
      </div>
      <div class="tbl heat"><table><thead><tr><th>task</th>${THINK.map(m => `<th class="n">${esc(m.name)}, on</th>${m.off ? `<th class="n">off</th>` : ''}`).join('')}</tr></thead><tbody>
        ${TT.map(t => `<tr><td class="mono" style="white-space:nowrap">${esc(t)}</td>${THINK.map(m => heat(m.on.tasks[t]?.pass ?? 0, m.on.tasks[t]?.n ?? 0) + (m.off ? heat(m.off.tasks[t]?.pass ?? 0, m.off.tasks[t]?.n ?? 0) : '')).join('')}</tr>`).join('')}
      </tbody></table></div>` : ''}
      ${CONC.length > 1 ? `<div class="section-h"><h2>Several agents on one server</h2></div>
      <div class="grid2">
        <div class="card"><h3>Runs finished per hour</h3><p class="sub">Same tasks; K agents take jobs from one queue against one llama-server with a 256K unified KV cache (Qwen3.8-27B UD-Q6_K: 8 slots; Qwen4-35B-A3B UD-Q6_K_XL: 4 slots).</p><div id="g-conc"></div></div>
        <div class="card"><h3>Time per agent turn</h3><p class="sub">Elapsed time × agents ÷ turns. With Qwen3.8 four agents make each turn about four times as long; with Qwen4 under three times.</p><div id="g-turn"></div></div>
      </div>
      <div class="note"><b>It depends on the model.</b> Qwen3.8-27B (dense): four agents at once finish no sooner than one. Its agent turns are mostly prompt processing, which already keeps the GPUs busy with one agent, and the gain there is the tensor split. Qwen4-35B-A3B (MoE, ~3B active): four agents do about 1.6 times the runs an hour of one, because its turns are mostly generation, which batching speeds up. Pass rates (${CONC.map(a => `${a.pass}/${a.runs}`).join(', ')}) are within noise. The 1-agent Qwen3.8 tensor run and the 4-agent Qwen4 run are one repeat each.</div>` : ''}
      ${(D.m.dsh || []).length ? `<div class="section-h"><h2>In the DeepSeek harness</h2></div>
      <p class="sub" style="color:var(--ink-2);margin:-6px 0 12px">Eight of the synthetic tasks, twice each, in a full coding agent (dsh) instead of the small loop, graded by the same hidden tests. It can take tool calls the normal way or as JavaScript the model writes. ${docBySlug('agnes-31-flash') ? `<a href="/doc/agnes-31-flash">Write-up</a>.` : ''}</p>
      <div class="grid2"><div class="card"><h3>Runs that pass</h3><p class="sub">Out of 16.</p><div id="g-dsh"></div></div>
        <div class="card"><h3>Tool calls that failed</h3><p class="sub">Percent of the calls made. The harness returns the error and the model tries again.</p><div id="g-dshf"></div></div></div>` : ''}
      <div class="section-h"><h2>Per task</h2></div>
      <p class="sub" style="color:var(--ink-2);margin:-6px 0 12px">Runs passing out of runs made. Partial runs covered only the first few tasks of the first repeat.</p>
      <div class="tbl heat"><table><thead><tr><th>task</th><th>source</th>${L.map(a => `<th class="n">${esc(name(a).replace(/ ((UD-)?Q\d|\().*$/, ''))}${a.repeats < 3 ? ' <small>(partial)</small>' : ''}</th>`).join('')}</tr></thead><tbody>
        ${tasks.map(t => `<tr><td class="mono" style="white-space:nowrap">${esc(t)}</td><td>${esc(KIND[kinds[t]] || kinds[t])}</td>${L.map(a => heat(a.tasks[t]?.pass ?? 0, a.tasks[t]?.n ?? 0)).join('')}</tr>`).join('')}
      </tbody></table></div>
      <div class="note">${(() => {
        const best = [...full].sort((a, b) => b.pass - a.pass)[0];
        const nobody = tasks.filter(t => full.every(a => (a.tasks[t]?.pass ?? 0) === 0));
        const bad = full.reduce((n, a) => n + a.bad, 0);
        return (best ? `<b>Best: ${esc(name(best))}, ${best.pass}/${best.runs}</b> (${full.map(a => `${esc(name(a))} ${a.pass}/${a.runs}`).join(', ')}). With 63 runs the 95% interval is about ±10-12 points, so gaps under about 6 runs are noise. ` : '')
          + (bad ? `${bad} malformed tool calls in all.` : `No model made a malformed tool call.`)
          + (nobody.length ? ` Tasks no model has passed: ${nobody.map(t => `<span class="mono">${esc(t)}</span>`).join(', ')}.` : ' Every task has now been passed by at least one model.')
          + ` Huihui (abliterated) and stock Qwen3.8-27B tie at 42/63: abliteration costs nothing here.`;
      })()}</div>
      ${footer()}</div>`;
    const tipFor = a => tipRows(name(a), [['runs pass', `${a.pass} / ${a.runs}`], ['said done', `${a.claimed} (${a.claimed - a.fc} correct)`], ['false claims', String(a.fc)],
      ['turn limit', String(a.limit)], ['malformed calls', String(a.bad)], ['turns / run', fmt(a.turns, 1)], ['wall / run', a.wall + ' s'], ['completion tokens / run', fmtInt(a.tokens)],
      ...(a.repeats < 3 ? full.map(f => [`${name(f)}, same runs`, `${same(a, f)} / ${a.runs}`]) : []), ['preset', a.preset], ['llama.cpp', a.build], ['file', a.path]]);
    hbar($('#g-pass'), L.map(a => ({ label: name(a), value: pct(a), dim: a.repeats < 3, text: `${fmt(pct(a), 0)}%  (${a.pass}/${a.runs}${a.repeats < 3 ? ', partial' : ''})`, href: fileHref(a.summary), tip: tipFor(a) })), { labW: 240, rowH: 26, max: 100, step: 25, dec: 0 });
    if (THINK.length) {
      const row = (m, a, on) => { const [k, n] = sub8(a); return { label: on ? m.name : `${m.name}, thinking off`, value: 100 * k / n, dim: !on, text: `${k}/${n}`, href: fileHref(a.summary),
        tip: tipRows(`${m.name}, thinking ${on ? 'on' : 'off'}`, [['runs pass, these 8 tasks', `${k} / ${n}`], ...(on ? [['false claims', String(a.fc)], ['turn limit', String(a.limit)], ['turns / run', fmt(a.turns, 1)],
          ['wall / run', a.wall + ' s'], ['completion tokens / run', fmtInt(a.tokens)]] : []), ['preset', a.preset], ['file', a.path]]) }; };
      hbar($('#g-think'), THINK.flatMap(m => [row(m, m.on, true), ...(m.off ? [row(m, m.off, false)] : [])]), { labW: 240, rowH: 26, max: 100, dec: 0 });
      hbar($('#g-thinkt'), THINK.filter(m => !m.untimed).map(m => ({ label: m.name, value: m.on.wall_min, cls: 'alt', text: fmt(m.on.wall_min, 1) + ' min', href: fileHref(m.on.summary), tip: tipFor(m.on) })), { labW: 240, rowH: 26, dec: 1 });
    }
    if ((D.m.dsh || []).length) {
      const tip = r => tipRows(`${r.name}, ${r.how}`, [['runs pass', `${r.pass} / ${r.runs}`], ['tool calls', String(r.calls)], ['failed', String(r.failed)], ['file', r.path]]);
      hbar($('#g-dsh'), D.m.dsh.map(r => ({ label: `${r.name}, ${r.how}`, value: r.pass, text: `${r.pass}/${r.runs}`, href: fileHref(r.path), tip: tip(r) })), { labW: 260, rowH: 26, max: 16, dec: 0 });
      hbar($('#g-dshf'), D.m.dsh.map(r => ({ label: `${r.name}, ${r.how}`, value: 100 * r.failed / r.calls, cls: 'alt', text: `${fmt(100 * r.failed / r.calls, 0)}%  (${r.failed}/${r.calls})`, href: fileHref(r.path), tip: tip(r) })), { labW: 260, rowH: 26, dec: 0 });
    }
    if (CONC.length > 1) {
      const rph = a => 60 * a.runs / a.elapsed, spt = a => 60 * a.elapsed * a.workers / a.turns_sum;
      const ctip = a => tipRows(concName(a), [['runs', String(a.runs)], ['runs pass', `${a.pass} / ${a.runs}`], ['false claims', String(a.fc)], ['elapsed', fmt(a.elapsed, 1) + ' min'],
        ['runs / hour', fmt(rph(a), 1)], ['s / turn', fmt(spt(a), 1)], ['llama.cpp', a.build], ['file', a.path]]);
      hbar($('#g-conc'), CONC.map(a => ({ label: concName(a), value: rph(a), text: fmt(rph(a), 0), href: fileHref(a.summary), tip: ctip(a) })), { labW: 240, rowH: 26, dec: 0 });
      hbar($('#g-turn'), CONC.map(a => ({ label: concName(a), value: spt(a), cls: 'alt', text: fmt(spt(a), 1) + ' s', href: fileHref(a.summary), tip: ctip(a) })), { labW: 240, rowH: 26, dec: 1 });
    }
    hbar($('#g-fail'), full.flatMap(a => [
      { label: `${name(a).replace(/ ((UD-)?Q\d|\().*$/, '')}: false claims`, value: a.fc, cls: 'alt', href: fileHref(a.summary), tip: tipFor(a) },
      { label: `${name(a).replace(/ ((UD-)?Q\d|\().*$/, '')}: turn limit`, value: a.limit, cls: 'c3', href: fileHref(a.summary), tip: tipFor(a) }]), { labW: 240, rowH: 24, dec: 0 });
  }
  function arcPage() {
    setTitle('Arc B580');
    const A = D.m.arc || [];
    const NAMES = {
      'qwen3.5-9B-Q8_0': 'Qwen3.5-9B Q8_0', 'qwen3.5-9B-Q4_K_M': 'Qwen3.5-9B Q4_K_M', 'qwen3.5-9B-Q4_0': 'Qwen3.5-9B Q4_0',
      'gpt-oss-20b-MXFP4': 'gpt-oss-20b, all on GPU', 'gpt-oss-20b-MXFP4-ncmoe2': 'gpt-oss-20b, -ncmoe 2',
      'qwen3.6-35B-A3B-Q4_K_M-ncmoe22': 'Qwen3.6-35B-A3B Q4_K_M, -ncmoe 22',
    };
    const labels = [...new Set(A.map(r => r.label))].sort((a, b) => Object.keys(NAMES).indexOf(a) - Object.keys(NAMES).indexOf(b));
    const get = (l, be) => A.find(r => r.label === l && r.backend === be);
    const BE = [['vulkan', 'Vulkan'], ['sycl', 'SYCL']];
    const both = labels.filter(l => get(l, 'vulkan') && get(l, 'sycl'));
    const ratios = both.map(l => get(l, 'sycl').tests.tg.ts / get(l, 'vulkan').tests.tg.ts);
    const best = [...A].filter(r => r.tests.tg).sort((a, b) => b.tests.tg.ts - a.tests.tg.ts)[0];
    const moe = get('qwen3.6-35B-A3B-Q4_K_M-ncmoe22', 'sycl');
    const doc = docBySlug('arc-b580');
    const RPC_NAMES = { 'a-4dev': 'A: 11/23/8/52 layers', 'a2-4dev-full': 'A2: 13/28/8/45 layers', 'c-localram': 'C: A2 + 10 layers of experts in local RAM' };
    const RPC = (D.m.rpc || []).filter(r => RPC_NAMES[r.label]).sort((a, b) => Object.keys(RPC_NAMES).indexOf(a.label) - Object.keys(RPC_NAMES).indexOf(b.label));
    const legend = `<div class="legend">${BE.map(([, n], i) => `<span><i style="background:var(--s${i + 1})"></i>${n}</span>`).join('')}</div>`;
    const card = (id, h, sub) => `<div class="card"><h3>${h}</h3><p class="sub">${sub}</p>${legend}<div id="${id}"></div></div>`;
    app.innerHTML = `<div class="wrap">
      <div class="page-h"><div class="eyebrow">Second machine · ubuntulocal</div><h1>Intel Arc B580: Vulkan against SYCL</h1>
      <p>The same llama.cpp commit built twice on a 12 GB Arc B580 (Ryzen 9 5950X, DDR4-3200), run with identical <span class="mono">llama-bench</span> arguments: <span class="mono">-ngl 99 -fa 1</span>, 512-token prompt, 128 generated tokens, empty and 16K deep, 3 repetitions. Not comparable with the RDNA4 numbers elsewhere on this site. Write-up: ${doc ? `<a href="/doc/arc-b580">arc-b580.md</a>` : 'arc-b580.md'} · evidence: <a href="/files/benchmarks/raw/arc-b580/">raw/arc-b580/</a>.</p></div>
      <div class="tiles">
        <div class="tile"><div class="v">${ratios.length ? `${fmt(Math.min(...ratios), 1)}-${fmt(Math.max(...ratios), 1)}` : '—'}<small>×</small></div><div class="k">SYCL over Vulkan, generation</div><div class="s">${both.length} configs run on both builds</div></div>
        <div class="tile"><div class="v">${best ? fmt(best.tests.tg.ts, 1) : '—'}<small>tok/s</small></div><div class="k">Fastest generation</div><div class="s">${best ? esc(NAMES[best.label] || best.label) + ', ' + (best.backend === 'sycl' ? 'SYCL' : 'Vulkan') : ''}</div></div>
        <div class="tile"><div class="v">${moe ? fmt(moe.tests.tg.ts, 1) : '—'}<small>tok/s</small></div><div class="k">35B MoE on a 12 GB card</div><div class="s">${moe ? `${fmt(moe.size, 1)} GiB, ${moe.ncmoe} of 40 expert layers in RAM` : ''}</div></div>
      </div>
      <div class="grid2">
        ${card('a-tg', 'Generation, empty context', 'tg128, tok/s. Hover for spread and file.')}
        ${card('a-tgd', 'Generation, 16K deep', 'tg128 after 16,384 tokens of context, tok/s.')}
      </div>
      <div class="grid2" style="margin-top:16px">
        ${card('a-pp', 'Prompt reading, empty context', 'pp512, tok/s.')}
        ${card('a-ppd', 'Prompt reading, 16K deep', 'pp512 after 16,384 tokens of context, tok/s.')}
      </div>
      <p class="sub" style="color:var(--ink-2);margin:12px 0 0">gpt-oss-20b fits whole only on Vulkan: SYCL reports ~600 MiB less device memory and fails to allocate its compute buffer at 16K, so both builds were also run with two expert layers in RAM. Qwen3.6-35B-A3B needs 22 of its 40 expert layers in RAM to fit SYCL at 16K; Vulkan used the same split. The Q4 dense quants were requantized from the Q8_0.</p>
      ${RPC.length ? `<div class="section-h"><h2>Both machines over RPC: Qwen3-235B-A22B (2026-11-20)</h2>${docBySlug('rpc-qwen3-235b') ? `<a href="/doc/rpc-qwen3-235b">Write-up →</a>` : ''}</div>
      <p class="sub" style="color:var(--ink-2);margin:-6px 0 12px">UD-Q3_K_XL, ${fmt(RPC[0].size, 1)} GiB: fits neither box alone. This PC's RX 9070 XT + R9700 (ROCm 7.2.4) as the client, ubuntulocal's B580 and DDR4 behind <span class="mono">rpc-server</span> (Vulkan) over the direct 2.5 GbE cable; <span class="mono">-fa 1 -lm none</span>, 2 repetitions. The layers left in the server's DDR4 set the speed.</p>
      <div class="grid2">
        <div class="card"><h3>Generation</h3><p class="sub">tg128, tok/s.</p><div id="a-rpc-tg"></div></div>
        <div class="card"><h3>Prompt reading</h3><p class="sub">pp512, tok/s.</p><div id="a-rpc-pp"></div></div>
      </div>` : ''}
      ${footer()}</div>`;
    const tip = (r, k) => tipRows(`${NAMES[r.label] || r.label}, ${r.backend === 'sycl' ? 'SYCL' : 'Vulkan'}`, [
      ['this test', `${fmt(r.tests[k]?.ts, 1)} ± ${fmt(r.tests[k]?.sd, 2)} tok/s`], ['model', r.model], ['size', fmt(r.size, 2) + ' GiB'],
      ['expert layers in RAM', r.ncmoe ? String(r.ncmoe) : 'none'], ['llama.cpp', r.build], ['file', r.path]]);
    const rows = k => labels.flatMap(l => BE.map(([be], i) => {
      const r = get(l, be);
      return { label: i === 0 ? (NAMES[l] || l) : '', value: r?.tests[k]?.ts ?? null, cls: COLCLS[i], href: r ? fileHref(r.path) : null, tip: r ? tip(r, k) : null };
    }));
    const o = { labW: 230, rowH: 18 };
    hbar($('#a-tg'), rows('tg'), o);
    hbar($('#a-tgd'), rows('tg@16384'), o);
    hbar($('#a-pp'), rows('pp'), { ...o, dec: 0 });
    hbar($('#a-ppd'), rows('pp@16384'), { ...o, dec: 0 });
    if (RPC.length) {
      const rtip = (r, k) => tipRows(RPC_NAMES[r.label], [['this test', `${fmt(r.tests[k]?.ts, 2)} ± ${fmt(r.tests[k]?.sd, 2)} tok/s`],
        ['devices', r.dev], ['layers per device', r.ts], ['tensor overrides', r.ot && r.ot !== 'none' ? r.ot : null], ['backends', r.backends], ['llama.cpp', r.build], ['file', r.path]]);
      const rrows = k => RPC.map(r => ({ label: RPC_NAMES[r.label], value: r.tests[k]?.ts ?? null, href: fileHref(r.path), tip: rtip(r, k) }));
      hbar($('#a-rpc-tg'), rrows('tg'), { labW: 260, rowH: 24, dec: 2 });
      hbar($('#a-rpc-pp'), rrows('pp'), { labW: 260, rowH: 24, dec: 1 });
    }
  }


  // ------------------------------------------------------------------ pagoda demo (Pi + Qwen3.8-27B, unattended)
  function pagodaPage() {
    setTitle('Pagoda demo');
    const demo = (D.m.demos || []).find(d => d.id === 'pagoda');
    const R = demo?.stats;
    const doc = docBySlug('pi-pagoda-demo');
    const shots = D.files.filter(f => /^benchmarks\/pi-pagoda\/shots\/.+\.jpg$/.test(f.p)).map(f => f.p);
    const ORDER = ['ui-panel', 'pagoda', 'torii', 'pond', 'sunset-overview', 'night-overview', 'underside', 'overview-day'];
    shots.sort((a, b) => ORDER.indexOf(a.split('/').pop().slice(0, -4)) - ORDER.indexOf(b.split('/').pop().slice(0, -4)));
    const CAP = { 'ui-panel': 'Controls panel, 09:00', pagoda: 'The pagoda, 10:00', torii: 'Torii gate, lanterns, stepping stones', pond: 'Pond: the koi render black (no vertex normals)',
      'sunset-overview': 'Sunset, 18:30', 'night-overview': 'Night, 23:00: lanterns, fireflies, stars', underside: 'The island underside', 'overview-day': 'Overview, 09:00' };
    if (!demo || !R) { app.innerHTML = `<div class="wrap"><div class="empty">The demo was not part of this build.</div></div>`; return; }
    const sec = id => doc ? `/doc/pi-pagoda-demo/${id}` : '/';
    const hrs = Math.floor(R.wall_hours), mins = Math.round((R.wall_hours - hrs) * 60);
    const T = R.tasks.filter(t => t.minutes != null);
    app.innerHTML = `<div class="wrap">
      <div class="page-h"><div class="eyebrow">Demo · Pi coding agent · ${esc(Object.keys(R.model)[0].split('/').pop())}</div><h1>A 27B model built this, unattended, in ${hrs} h ${mins} min</h1>
      <p>The Pi coding agent ran only <b>Qwen3.8-27B Q8_0</b> from this machine's llama.cpp router and built a real-time Three.js scene from a written brief: 16 tasks, one Pi session each, handing off through a file. Nobody reviewed code or answered questions during the run. The model takes no image input, so it judged its own work from image statistics and pixel probes, never by looking. Write-up: ${doc ? `<a href="/doc/pi-pagoda-demo">pi-pagoda-demo.md</a>` : 'pi-pagoda-demo.md'} · evidence: <a href="/files/benchmarks/pi-pagoda/">benchmarks/pi-pagoda/</a>.</p></div>
      <div class="demo-frame" id="demo-frame">
        <img src="/raw/benchmarks/pi-pagoda/shots/ui-panel.jpg" alt="The pagoda garden with its controls panel">
        <div class="demo-cta"><button class="btn primary" id="demo-run">▶ Run the live scene here</button><a class="btn" href="${esc(demo.url)}" target="_blank" rel="noopener">Open full screen ↗</a>${demo.repo ? `<a class="btn" href="https://github.com/${esc(demo.repo)}" target="_blank" rel="noopener">${GH} Source</a>` : ''}<span>WebGL2 · ${(demo.bytes / 1e6).toFixed(1)} MB · desktop GPU recommended · keys 1-5, N, Space</span></div>
      </div>
      <div class="tiles">
        <div class="tile"><div class="v">${hrs}<small>h</small> ${mins}<small>min</small></div><div class="k">Wall clock, unattended</div><div class="s">one manual restart (T07)</div></div>
        <div class="tile"><div class="v">${R.tasks.length}<small>/ ${R.tasks.length}</small></div><div class="k">Tasks done</div><div class="s">${R.sessions} Pi sessions</div></div>
        <div class="tile"><div class="v">${fmtInt(R.tool_calls)}</div><div class="k">Tool calls</div><div class="s">${R.compactions} context compactions</div></div>
        <div class="tile"><div class="v">${fmt(R.tokens.output / 1e6, 2)}<small>M</small></div><div class="k">Tokens generated</div><div class="s">${fmt((R.tokens.prompt_cached + R.tokens.prompt_uncached) / 1e6, 1)}M prompt, ${Math.round(100 * R.tokens.prompt_cached / (R.tokens.prompt_cached + R.tokens.prompt_uncached))}% cached</div></div>
        <div class="tile"><div class="v">60<small>fps</small></div><div class="k">Every review view</div><div class="s">1600x900, RX 9070 XT, 0 console errors</div></div>
      </div>
      <div class="grid2">
        <div class="card"><h3>Minutes per task</h3><p class="sub">From the previous task's end to this one's <span class="mono">task_complete</span>. Orange: handed off as partial at least once. Hover for what the session did.</p><div id="pg-tasks"></div><div class="foot">Source: <a href="/files/benchmarks/pi-pagoda/run-stats.json">run-stats.json</a> · <a href="/files/benchmarks/pi-pagoda/loop/loop-log.tsv">loop-log.tsv</a></div></div>
        <div class="card"><h3>Tokens generated per Pi session</h3><p class="sub">Output tokens, thinking included, in time order. Hover for duration, tool calls and compactions.</p><div id="pg-sess"></div><div class="foot">Recomputed from Pi's session files by <a href="/files/benchmarks/pi-pagoda/collect.py">collect.py</a></div></div>
      </div>
      <div class="note" style="margin-top:18px"><b>What a blind 27B misses.</b> The model scored its own work 4 of 5 on every realism line without seeing it. The screenshots show what slipped through: the koi render as black shapes (the merged mesh has no normals), the grass texture tiles into a checkerboard, and the haze under the island glows white at night. Its numeric checks did catch two real three.js traps: NaN from the Sky addon's clouds and the Water addon's mirror plane. <a href="${sec('what-the-27b-could-not-see')}">More →</a></div>
      <div class="section-h"><h2>Final screenshots</h2><a href="/files/benchmarks/pi-pagoda/shots/">All files →</a></div>
      <div class="figs">${shots.map(f => { const n = f.split('/').pop().slice(0, -4); return `<a class="card fig" href="/files/${esc(f)}"><img src="/raw/${esc(f)}" alt="${esc(CAP[n] || n)}" loading="lazy"><span class="figcap">${esc(CAP[n] || n)}</span></a>`; }).join('')}</div>
      <div class="section-h"><h2>How the loop works</h2>${doc ? `<a href="${sec('how-the-loop-works')}">In the write-up →</a>` : ''}</div>
      <div class="doccards">
        <a class="doccard" href="/files/benchmarks/pi-pagoda/loop/AGENTS.md"><b>AGENTS.md</b><span>Working rules: one task per session, never ask, fixed finishing order</span></a>
        <a class="doccard" href="/files/benchmarks/pi-pagoda/loop/project.md"><b>project.md</b><span>The brief, acceptance checks and realism rubric</span></a>
        <a class="doccard" href="/files/benchmarks/pi-pagoda/loop/tasks.md"><b>tasks.md</b><span>16 tasks with Done-when lines, final state</span></a>
        <a class="doccard" href="/files/benchmarks/pi-pagoda/loop/goal-loop.ts"><b>goal-loop.ts</b><span>Pi extension: task_complete starts a fresh session</span></a>
        <a class="doccard" href="/files/benchmarks/pi-pagoda/loop/shot.mjs"><b>shot.mjs</b><span>Headless Chrome check: screenshots, errors, FPS, image stats</span></a>
        <a class="doccard" href="/files/benchmarks/pi-pagoda/loop/decisions.md"><b>decisions.md</b><span>Every call the model made on its own, with a reason</span></a>
        ${docBySlug('loop-templates-pi-goal-loop-readme') ? `<a class="doccard" href="/doc/loop-templates-pi-goal-loop-readme"><b>loop templates/pi-goal-loop</b><span>Reusable version with the fixes from this run, and init.sh</span></a>` : ''}
      </div>
      <p class="sub" style="color:var(--ink-2);margin:14px 0 0">The live scene is the run's final commit ${demo.repo ? `<a class="mono" href="https://github.com/${esc(demo.repo)}/commit/${esc(demo.commit)}" target="_blank" rel="noopener">${esc(demo.commit)}</a> of <a href="https://github.com/${esc(demo.repo)}" target="_blank" rel="noopener">${esc(demo.repo)}</a>` : `<span class="mono">${esc(demo.commit)}</span>`}, served unchanged (${demo.files} files; three.js trimmed to the modules the scene imports).</p>
      ${footer()}</div>`;
    const tTip = t => tipRows(t.task, [['minutes', fmt(t.minutes, 1)], ['partial handoffs', t.partials ? String(t.partials) : null], ['task_complete calls', String(t.calls)], ['finished', (t.end || '').slice(11, 16) + ' UTC'], ['summary', (t.summary || '').slice(0, 260) + ((t.summary || '').length > 260 ? '…' : '')]]);
    hbar($('#pg-tasks'), T.map(t => ({ label: t.task, value: t.minutes, text: fmt(t.minutes, 0) + ' min', cls: t.partials ? 'alt' : '', tip: tTip(t) })), { labW: 60, rowH: 20, dec: 0 });
    hbar($('#pg-sess'), R.per_session.map((s, i) => ({ label: `${i + 1} · ${s.start.slice(11, 16)}`, value: s.output_tokens, text: fmt(s.output_tokens / 1000, 0) + 'K',
      tip: tipRows(`Session ${i + 1}`, [['started', s.start.slice(11, 16) + ' UTC'], ['minutes', fmt(s.minutes, 0)], ['tokens generated', fmtInt(s.output_tokens)], ['tool calls', String(s.tool_calls)], ['task_complete calls', String(s.task_complete)], ['compactions', s.compactions ? String(s.compactions) : null]]) })),
      { labW: 90, rowH: 16, tickFmt: v => fmtInt(v / 1000) + 'K' });
    $('#demo-run').addEventListener('click', () => {
      $('#demo-frame').innerHTML = `<iframe src="${esc(demo.url)}" title="Pagoda garden, live" allow="fullscreen" loading="eager"></iframe>`;
    });
  }

  // ------------------------------------------------------------------ boids demo (Pi + Ternary-Bonsai-2.5-27B, unattended)
  function boidsPage() {
    setTitle('Boids demo');
    const demo = (D.m.demos || []).find(d => d.id === 'boids');
    const R = demo?.stats;
    if (!demo || !R) { app.innerHTML = `<div class="wrap"><div class="empty">The demo was not part of this build.</div></div>`; return; }
    const E = 'benchmarks/pi-bonsai-boids';
    const ORDER = ['default', 'obstacle', 'stress', 'flock_a', 'flock_b', 'flock_c', 'flock_d', 't07'];
    const CAP = { default: 'Default view, 500 boids, controls panel', obstacle: 'Final obstacle view: the flock bends around it (closest boid 136 px from the centre, radius 100)',
      stress: '3,000 boids: 3.3 ms per simulation step, 60 fps', flock_a: 'Flocking, frame A', flock_b: 'Flocking, frame B', flock_c: 'Flocking, ~3 s before frame D', flock_d: 'Flocking, ~3 s after frame C',
      t07: 'T07 robustness run: boids still cross the small obstacles; T09 steepened the avoidance force' };
    const shots = D.files.filter(f => f.p.startsWith(E + '/shots/') && f.p.endsWith('.png')).map(f => f.p)
      .sort((a, b) => ORDER.indexOf(a.split('/').pop().slice(0, -4)) - ORDER.indexOf(b.split('/').pop().slice(0, -4)));
    const hrs = Math.floor(R.wall_hours), mins = Math.round((R.wall_hours - hrs) * 60);
    const models = Object.entries(R.model);
    const vision = models.filter(([k]) => k.includes('vision')).reduce((n, [, v]) => n + v, 0);
    const gh = demo.repo ? `https://github.com/${esc(demo.repo)}` : null;
    const T = R.tasks.filter(t => t.minutes != null);
    app.innerHTML = `<div class="wrap">
      <div class="page-h"><div class="eyebrow">Demo · Pi coding agent · Ternary-Bonsai-2.5-27B Q2_0</div><h1>A 2-bit ternary 27B built this, unattended, in ${hrs} h ${mins} min</h1>
      <p>The Pi coding agent ran <a href="/model/bonsai2.5-27B-ternary-Q2_0-mtp">Ternary-Bonsai-2.5-27B</a> (weights in {-1, 0, +1}, 92 tok/s with MTP on this box) from the llama.cpp router and built a boids flocking simulation from a written brief: the whole simulation in a Web Worker, neighbours found through a spatial grid, obstacle avoidance, live controls. 10 tasks over ${R.sessions} Pi sessions, handing off through a file; nobody reviewed code or answered questions. The last ${vision} of ${R.sessions} sessions ran the vision preset, so unlike the <a href="/pagoda">pagoda run</a> the model looked at its own screenshots. Evidence: <a href="/files/${E}/">${E}/</a>${gh ? ` · source: <a href="${gh}" target="_blank" rel="noopener">${esc(demo.repo)}</a>` : ''}.</p></div>
      <div class="demo-frame" id="demo-frame">
        <img src="/raw/${E}/shots/default.png" alt="The boids simulation with its controls panel">
        <div class="demo-cta"><button class="btn primary" id="demo-run">▶ Run the live simulation here</button><a class="btn" href="${esc(demo.url)}" target="_blank" rel="noopener">Open full screen ↗</a>${gh ? `<a class="btn" href="${gh}" target="_blank" rel="noopener">${GH} Source</a>` : ''}<span>Canvas 2D + Web Worker · ${(demo.bytes / 1e3).toFixed(0)} KB · click to add or remove obstacles</span></div>
      </div>
      <div class="tiles">
        <div class="tile"><div class="v">${hrs}<small>h</small> ${mins}<small>min</small></div><div class="k">Wall clock, unattended</div><div class="s">0 partial hand-offs</div></div>
        <div class="tile"><div class="v">${R.tasks.length}<small>/ ${R.tasks.length}</small></div><div class="k">Tasks done</div><div class="s">${R.sessions} Pi sessions</div></div>
        <div class="tile"><div class="v">${fmtInt(R.tool_calls)}</div><div class="k">Tool calls</div><div class="s">${R.compactions} context compaction${R.compactions === 1 ? '' : 's'}</div></div>
        <div class="tile"><div class="v">${fmt(R.tokens.output / 1e3, 0)}<small>K</small></div><div class="k">Tokens generated</div><div class="s">${fmt((R.tokens.prompt_cached + R.tokens.prompt_uncached) / 1e6, 1)}M prompt, ${Math.round(100 * R.tokens.prompt_cached / (R.tokens.prompt_cached + R.tokens.prompt_uncached))}% cached</div></div>
        <div class="tile"><div class="v">3.3<small>ms</small></div><div class="k">Sim step at 3,000 boids</div><div class="s">60 fps; grid 17.4x faster than brute force</div></div>
      </div>
      <div class="grid2">
        <div class="card"><h3>Minutes per task</h3><p class="sub">From the previous task's end to this one's <span class="mono">task_complete</span>. Hover for what the session did.</p><div id="bd-tasks"></div><div class="foot">Source: <a href="/files/${E}/run-stats.json">run-stats.json</a> · <a href="/files/${E}/loop/loop-log.tsv">loop-log.tsv</a></div></div>
        <div class="card"><h3>Tokens generated per Pi session</h3><p class="sub">Output tokens, thinking included, in time order. Orange: the vision preset. Hover for duration and tool calls.</p><div id="bd-sess"></div><div class="foot">Recomputed from Pi's session files by <a href="/files/benchmarks/pi-pagoda/collect.py">collect.py</a></div></div>
      </div>
      <div class="note" style="margin-top:18px"><b>Self-review with eyes.</b> T09 told the model to open every screenshot and look. It retuned alignment and obstacle weights for clearer flocks, steepened the avoidance force so no boid gets inside an obstacle, and moved the obstacle view into a flock's path; then scored itself flocking 4, obstacle 5, concurrency 4, performance 4, clarity 4. All seven acceptance checks were re-run in the final session: <a href="/files/${E}/loop/goal-met.md">goal-met.md</a>.</div>
      <div class="section-h"><h2>Final screenshots</h2><a href="/files/${E}/shots/">All files →</a></div>
      <div class="figs">${shots.map(f => { const n = f.split('/').pop().slice(0, -4); return `<a class="card fig" href="/files/${esc(f)}"><img src="/raw/${esc(f)}" alt="${esc(CAP[n] || n)}" loading="lazy"><span class="figcap">${esc(CAP[n] || n)}</span></a>`; }).join('')}</div>
      <div class="section-h"><h2>How the loop works</h2><a href="/pagoda">Same loop as the pagoda run →</a></div>
      <div class="doccards">
        <a class="doccard" href="/files/${E}/loop/project.md"><b>project.md</b><span>The brief, seven acceptance checks and the rubric</span></a>
        <a class="doccard" href="/files/${E}/loop/tasks.md"><b>tasks.md</b><span>10 tasks with Done-when lines, final state</span></a>
        <a class="doccard" href="/files/${E}/loop/AGENTS.md"><b>AGENTS.md</b><span>Working rules: one task per session, never ask</span></a>
        <a class="doccard" href="/files/${E}/loop/decisions.md"><b>decisions.md</b><span>Every call the model made on its own, with a reason</span></a>
        <a class="doccard" href="/files/${E}/loop/shot.mjs"><b>shot.mjs</b><span>Headless Chrome check: screenshots, errors, FPS, diagnostics</span></a>
        <a class="doccard" href="/files/${E}/loop/goal-loop.ts"><b>goal-loop.ts</b><span>Pi extension: task_complete starts a fresh session</span></a>
      </div>
      <p class="sub" style="color:var(--ink-2);margin:14px 0 0">The live simulation is the run's final commit ${gh ? `<a class="mono" href="${gh}/commit/${esc(demo.commit)}" target="_blank" rel="noopener">${esc(demo.commit)}</a> of <a href="${gh}" target="_blank" rel="noopener">${esc(demo.repo)}</a>` : `<span class="mono">${esc(demo.commit)}</span>`}, served unchanged (${demo.files} files, no dependencies).</p>
      ${footer()}</div>`;
    const tTip = t => tipRows(t.task, [['minutes', fmt(t.minutes, 1)], ['finished', (t.end || '').slice(11, 16) + ' UTC'], ['summary', (t.summary || '').slice(0, 260) + ((t.summary || '').length > 260 ? '…' : '')]]);
    hbar($('#bd-tasks'), T.map(t => ({ label: t.task, value: t.minutes, text: fmt(t.minutes, 0) + ' min', tip: tTip(t) })), { labW: 60, rowH: 20, dec: 0 });
    hbar($('#bd-sess'), R.per_session.map((s, i) => ({ label: `${i + 1} · ${s.start.slice(11, 16)}`, value: s.output_tokens, text: fmt(s.output_tokens / 1000, 0) + 'K', cls: s.vision ? 'alt' : '',
      tip: tipRows(`Session ${i + 1}`, [['started', s.start.slice(11, 16) + ' UTC'], ['preset', s.model || null], ['minutes', fmt(s.minutes, 0)], ['tokens generated', fmtInt(s.output_tokens)], ['tool calls', String(s.tool_calls)], ['compactions', s.compactions ? String(s.compactions) : null]]) })),
      { labW: 90, rowH: 16, tickFmt: v => fmtInt(v / 1000) + 'K' });
    $('#demo-run').addEventListener('click', () => {
      $('#demo-frame').innerHTML = `<iframe src="${esc(demo.url)}" title="Boids simulation, live" allow="fullscreen" loading="eager"></iframe>`;
    });
  }

  // ------------------------------------------------------------------ coast road demo (Pi + Qwen4-35B-A3B, unattended)
  function coastRoadPage() {
    setTitle('Coast Road demo');
    const demo = (D.m.demos || []).find(d => d.id === 'coast-road');
    const R = demo?.stats;
    if (!demo || !R) { app.innerHTML = `<div class="wrap"><div class="empty">The demo was not part of this build.</div></div>`; return; }
    const E = 'benchmarks/pi-coast-road';
    const ORDER = ['chase-day', 'golden-hour', 'night-lighthouse', 'night', 'lighthouse', 'drone', 'chase-curve', 'hood', 'side', 'orbit', 'ui-panel'];
    const CAP = { 'chase-day': 'Chase camera, 10:00', 'golden-hour': 'Golden hour, 18:48: long shadows, warm light',
      'night-lighthouse': 'Night, from the lighthouse camera: lantern, beam and keeper\'s cottage', night: 'Night chase: headlight pool, red tail lights, stars',
      lighthouse: 'Lighthouse camera by day, looking back over the hills', drone: 'Drone camera: the road through hills and forest, sea on the horizon',
      'chase-curve': 'Chase camera on a curve, 14:00', hood: 'Hood camera down the road', side: 'Side tracking camera, 16:00', orbit: 'Orbit camera',
      'ui-panel': 'Controls panel: time, speed, cameras, toggles, quality' };
    const shots = D.files.filter(f => f.p.startsWith(E + '/shots/') && f.p.endsWith('.jpg')).map(f => f.p)
      .sort((a, b) => ORDER.indexOf(a.split('/').pop().slice(0, -4)) - ORDER.indexOf(b.split('/').pop().slice(0, -4)));
    const hrs = Math.floor(R.wall_hours), mins = Math.round((R.wall_hours - hrs) * 60);
    const gh = demo.repo ? `https://github.com/${esc(demo.repo)}` : null;
    const T = R.tasks.filter(t => t.minutes != null);
    const parts = R.tasks.reduce((n, t) => n + (t.partials || 0), 0);
    const idle = R.per_session.filter(s => !s.output_tokens).length;
    app.innerHTML = `<div class="wrap">
      <div class="page-h"><div class="eyebrow">Demo · Pi coding agent · Qwen4-35B-A3B UD-Q6_K_XL</div><h1>Qwen4-35B-A3B built this drive to a lighthouse, unattended, in ${hrs} h ${mins} min</h1>
      <p>The Pi coding agent ran <a href="/model/qwen4-35B-A3B-UD-Q6_K_XL">Qwen4-35B-A3B</a> (35B MoE, about 3B active, 106 tok/s with MTP on this box) from the llama.cpp router and built a real-time Three.js scene from a written brief: a car that drives itself around a 3.5 km road through procedural hills and forest, a lighthouse on a sea headland whose beam sweeps at night, a day/night cycle, six cameras and a controls panel. ${R.tasks.length} tasks over ${R.sessions} Pi sessions, handing off through a file; nobody reviewed code or answered questions. The model accepts images, so it looked at its own screenshots. Thinking was Pi's <span class="mono">medium</span> (an 8K-token budget per turn). Evidence: <a href="/files/${E}/">${E}/</a>${gh ? ` · source: <a href="${gh}" target="_blank" rel="noopener">${esc(demo.repo)}</a>` : ''}.</p></div>
      <div class="demo-frame" id="demo-frame">
        <img src="/raw/${E}/shots/chase-day.jpg" alt="The car on the coast road, chase camera">
        <div class="demo-cta"><button class="btn primary" id="demo-run">▶ Run the live scene here</button><a class="btn" href="${esc(demo.url)}" target="_blank" rel="noopener">Open full screen ↗</a>${gh ? `<a class="btn" href="${gh}" target="_blank" rel="noopener">${GH} Source</a>` : ''}<span>WebGL2 · ${(demo.bytes / 1e6).toFixed(1)} MB · keys 1-6 cameras, N day/night, Space pauses the car</span></div>
      </div>
      <div class="section-h"><h2>Screen recording</h2><a href="/media/coast-road-recording.webm">95 s, 720p →</a></div>
      <div class="card fig"><video src="/media/coast-road-recording.webm" poster="/raw/${E}/recording-poster.jpg" controls muted loop playsinline preload="none" style="width:100%;display:block;border-radius:8px"></video><span class="figcap">The finished scene in a desktop Chrome at 165 fps (the monitor's refresh), with the day cycle running: chase, hood and side cameras by day, golden hour, night with headlights, the drone view. Recorded after the run; nothing was changed.</span></div>
      <div class="tiles">
        <div class="tile"><div class="v">${hrs}<small>h</small> ${mins}<small>min</small></div><div class="k">Wall clock, unattended</div><div class="s">${parts} partial hand-offs</div></div>
        <div class="tile"><div class="v">${R.tasks.length}<small>/ ${R.tasks.length}</small></div><div class="k">Tasks done</div><div class="s">${R.sessions} Pi sessions</div></div>
        <div class="tile"><div class="v">${fmtInt(R.tool_calls)}</div><div class="k">Tool calls</div><div class="s">${R.compactions} context compaction${R.compactions === 1 ? '' : 's'}</div></div>
        <div class="tile"><div class="v">${fmt(R.tokens.output / 1e3, 0)}<small>K</small></div><div class="k">Tokens generated</div><div class="s">${fmt((R.tokens.prompt_cached + R.tokens.prompt_uncached) / 1e6, 1)}M prompt, ${Math.round(100 * R.tokens.prompt_cached / (R.tokens.prompt_cached + R.tokens.prompt_uncached))}% cached</div></div>
        <div class="tile"><div class="v">60<small>fps</small></div><div class="k">Every review view, 1600x900</div><div class="s">114-151 draw calls; 5,825 trees, 62K grass tufts</div></div>
      </div>
      <div class="grid2">
        <div class="card"><h3>Minutes per task</h3><p class="sub">From the previous task's end to this one's <span class="mono">task_complete</span>. Hover for what the session did.</p><div id="cr-tasks"></div><div class="foot">Source: <a href="/files/${E}/run-stats.json">run-stats.json</a> · <a href="/files/${E}/loop/loop-log.tsv">loop-log.tsv</a></div></div>
        <div class="card"><h3>Tokens generated per Pi session</h3><p class="sub">Output tokens, thinking included, in time order. Hover for duration and tool calls.</p><div id="cr-sess"></div><div class="foot">Recomputed from Pi's session files by <a href="/files/benchmarks/pi-pagoda/collect.py">collect.py</a></div></div>
      </div>
      <div class="note" style="margin-top:18px"><b>What the checks prove.</b> The final session re-ran all 11 acceptance checks (<a href="/files/${E}/loop/goal-met.md">goal-met.md</a>). Its own <a href="/files/${E}/loop/check-route.mjs">route check</a> samples 20 points of the loop: the car is on its lane centre at every one, the wheels sit within a millimetre of the road, it averages 59.8 km/h against 60 set, and the lighthouse is in the chase frame at 15 of 20. A <a href="/files/${E}/loop/check-controls.mjs">controls check</a> drives every panel control and passes 36/36. Every texture and model is generated in code. <a href="/files/${E}/goal-complete.png">Pi at the end of the run</a>: <span class="mono">goal_complete</span> accepted, status line <span class="mono">loop: goal met</span>.</div>
      <div class="note" style="margin-top:12px"><b>What the screenshots show.</b> The model scored itself 4 of 5 on all six rubric lines. Judged by eye, the lighting, golden hour and the night lighthouse earn that; the landscape and trees do not quite: the brief asked for stylised-realistic, not low-poly, and the car, trees and evenly green hills read as low-poly. Compared with the <a href="/pagoda">pagoda run</a> (a text-only model, 11.8 h) and the <a href="/boids">boids run</a>, this was the largest brief so far.</div>
      ${idle ? `<p class="sub" style="color:var(--ink-2);margin:12px 0 0">${idle} of the ${R.sessions} sessions did no work: Pi sent <span class="mono">reasoning_effort: medium</span>, which Qwen4's chat template does not accept, and the server answered HTTP 400 until the <a href="/files/patches/llama-per-request-thinking.patch">thinking patch</a> learned to map it to the nearest level.</p>` : ''}
      <div class="section-h"><h2>Final screenshots</h2><a href="/files/${E}/shots/">All files →</a></div>
      <div class="figs">${shots.map(f => { const n = f.split('/').pop().slice(0, -4); return `<a class="card fig" href="/files/${esc(f)}"><img src="/raw/${esc(f)}" alt="${esc(CAP[n] || n)}" loading="lazy"><span class="figcap">${esc(CAP[n] || n)}</span></a>`; }).join('')}</div>
      <div class="section-h"><h2>How the loop works</h2><a href="/doc/loop-templates-pi-goal-loop-readme">The pi goal loop template →</a></div>
      <div class="doccards">
        <a class="doccard" href="/files/${E}/loop/project.md"><b>project.md</b><span>The brief, 11 acceptance checks and the rubric</span></a>
        <a class="doccard" href="/files/${E}/loop/tasks.md"><b>tasks.md</b><span>16 tasks with Done-when lines, final state</span></a>
        <a class="doccard" href="/files/${E}/loop/AGENTS.md"><b>AGENTS.md</b><span>Working rules: one task per session, never ask</span></a>
        <a class="doccard" href="/files/${E}/loop/decisions.md"><b>decisions.md</b><span>Every call the model made on its own, with a reason</span></a>
        <a class="doccard" href="/files/${E}/loop/check-route.mjs"><b>check-route.mjs</b><span>The model's own check: 20 points of the loop</span></a>
        <a class="doccard" href="/files/${E}/loop/goal-loop.ts"><b>goal-loop.ts</b><span>Pi extension: task_complete starts a fresh session</span></a>
      </div>
      <p class="sub" style="color:var(--ink-2);margin:14px 0 0">The live scene is the run's final commit ${gh ? `<a class="mono" href="${gh}/commit/${esc(demo.commit)}" target="_blank" rel="noopener">${esc(demo.commit)}</a> of <a href="${gh}" target="_blank" rel="noopener">${esc(demo.repo)}</a>` : `<span class="mono">${esc(demo.commit)}</span>`}, served unchanged (${demo.files} files, three.js r187 vendored).</p>
      ${footer()}</div>`;
    const tTip = t => tipRows(t.task, [['minutes', fmt(t.minutes, 1)], ['finished', (t.end || '').slice(11, 16) + ' UTC'], ['partial hand-offs', t.partials ? String(t.partials) : null], ['summary', (t.summary || '').slice(0, 260) + ((t.summary || '').length > 260 ? '…' : '')]]);
    hbar($('#cr-tasks'), T.map(t => ({ label: t.task, value: t.minutes, text: fmt(t.minutes, 0) + ' min', tip: tTip(t) })), { labW: 60, rowH: 20, dec: 0 });
    hbar($('#cr-sess'), R.per_session.map((s, i) => ({ label: `${i + 1} · ${s.start.slice(11, 16)}`, value: s.output_tokens, text: fmt(s.output_tokens / 1000, 0) + 'K',
      tip: tipRows(`Session ${i + 1}`, [['started', s.start.slice(11, 16) + ' UTC'], ['minutes', fmt(s.minutes, 0)], ['tokens generated', fmtInt(s.output_tokens)], ['tool calls', String(s.tool_calls)], ['compactions', s.compactions ? String(s.compactions) : null]]) })),
      { labW: 90, rowH: 16, tickFmt: v => fmtInt(v / 1000) + 'K' });
    $('#demo-run').addEventListener('click', () => {
      $('#demo-frame').innerHTML = `<iframe src="${esc(demo.url)}" title="Coast Road, live" allow="fullscreen" loading="eager"></iframe>`;
    });
  }

  // ------------------------------------------------------------------ lanka village demo (Pi + Qwen4-35B-A3B, unattended)
  function villagePage() {
    setTitle('Lanka Village demo');
    const demo = (D.m.demos || []).find(d => d.id === 'lanka-village');
    const R = demo?.stats;
    if (!demo || !R) { app.innerHTML = `<div class="wrap"><div class="empty">The demo was not part of this build.</div></div>`; return; }
    const E = 'benchmarks/pi-lanka-village';
    const ORDER = ['bund-day', 'temple', 'village', 'paddy', 'drone', 'walk-path', 'morning-mist', 'bund-dusk', 'night', 'poya', 't10-cattle-shed', 'ui-panel'];
    const CAP = { 'bund-day': 'Bund camera, 10:00: the tank, buffalo in the shallows, the dagoba on the far shore',
      temple: 'Temple courtyard, 15:00: the dagoba, bo tree, image house and preaching hall',
      village: 'Village, 09:00: swept-earth compound, clay pots, well sweep, bullock cart, kitchen smoke',
      paddy: 'Paddy, 08:00: rice plots and the main channel (ela) from the sluice',
      drone: 'Drone camera, noon: tank, paddy grid, village and the temple across the water',
      'walk-path': 'Walk camera on the loop path, 16:00', 'morning-mist': 'Morning mist over the tank, 06:48',
      'bund-dusk': 'Dusk, 18:30: oil lamps (pahana) lit round the dagoba', night: 'Night in the temple courtyard, 22:00',
      poya: 'Poya: full moon over the tank, the dagoba lit white', 't10-cattle-shed': 'Village close-up: houses, compounds and fences',
      'ui-panel': 'Controls panel: time, cameras, wind, toggles, Poya, quality, seed' };
    const shots = D.files.filter(f => f.p.startsWith(E + '/shots/') && f.p.endsWith('.jpg')).map(f => f.p)
      .sort((a, b) => ORDER.indexOf(a.split('/').pop().slice(0, -4)) - ORDER.indexOf(b.split('/').pop().slice(0, -4)));
    const hrs = Math.floor(R.wall_hours), mins = Math.round((R.wall_hours - hrs) * 60);
    const gh = demo.repo ? `https://github.com/${esc(demo.repo)}` : null;
    const T = R.tasks.filter(t => t.minutes != null);
    const parts = R.tasks.reduce((n, t) => n + (t.partials || 0), 0);
    app.innerHTML = `<div class="wrap">
      <div class="page-h"><div class="eyebrow">Demo · Pi coding agent · Qwen4-35B-A3B UD-Q6_K_XL</div><h1>Qwen4-35B-A3B built this Sri Lankan village, unattended, in ${hrs} h ${mins} min</h1>
      <p><i>Wewai dagabai, gamai pansalai</i>: the tank, the dagoba, the village and the temple, the four parts of the old dry-zone village. The Pi coding agent ran <a href="/model/qwen4-35B-A3B-UD-Q6_K_XL">Qwen4-35B-A3B</a> from the llama.cpp router and built the whole scene in Three.js from a written brief: an irrigation tank (wewa) held by a bund, terraced paddy fed by a sluice and channels, a white bubble dagoba with a bo tree and temple buildings, a village of thatched mud houses, buffalo, egrets, kitchen smoke, oil lamps at dusk and a Poya full moon. ${R.tasks.length} tasks over ${R.sessions} Pi sessions, handing off through a file; nobody reviewed code or answered questions. The model accepts images and looked at its own screenshots. Everything is generated in code: no downloaded models or textures. Evidence: <a href="/files/${E}/">${E}/</a>${gh ? ` · source: <a href="${gh}" target="_blank" rel="noopener">${esc(demo.repo)}</a>` : ''}.</p></div>
      <div class="demo-frame" id="demo-frame">
        <img src="/raw/${E}/shots/temple.jpg" alt="The dagoba from the temple courtyard">
        <div class="demo-cta"><button class="btn primary" id="demo-run">▶ Run the live scene here</button><a class="btn" href="${esc(demo.url)}" target="_blank" rel="noopener">Open full screen ↗</a>${gh ? `<a class="btn" href="${gh}" target="_blank" rel="noopener">${GH} Source</a>` : ''}<span>WebGL2 · ${(demo.bytes / 1e6).toFixed(1)} MB · keys 1-7 cameras, N day/night, P Poya, Space pauses</span></div>
      </div>
      <div class="tiles">
        <div class="tile"><div class="v">${hrs}<small>h</small> ${mins}<small>min</small></div><div class="k">Wall clock, unattended</div><div class="s">${parts} partial hand-offs</div></div>
        <div class="tile"><div class="v">${R.tasks.length}<small>/ ${R.tasks.length}</small></div><div class="k">Tasks done</div><div class="s">${R.sessions} Pi sessions</div></div>
        <div class="tile"><div class="v">${fmtInt(R.tool_calls)}</div><div class="k">Tool calls</div><div class="s">${R.compactions} context compaction${R.compactions === 1 ? '' : 's'}</div></div>
        <div class="tile"><div class="v">${fmt(R.tokens.output / 1e3, 0)}<small>K</small></div><div class="k">Tokens generated</div><div class="s">${fmt((R.tokens.prompt_cached + R.tokens.prompt_uncached) / 1e6, 1)}M prompt, ${Math.round(100 * R.tokens.prompt_cached / (R.tokens.prompt_cached + R.tokens.prompt_uncached))}% cached</div></div>
        <div class="tile"><div class="v">60<small>fps</small></div><div class="k">Every review view, 1600x900</div><div class="s">at most 545 draw calls; 2,793 trees, 15 houses</div></div>
      </div>
      <div class="grid2">
        <div class="card"><h3>Minutes per task</h3><p class="sub">From the previous task's end to this one's <span class="mono">task_complete</span>. Hover for what the session did.</p><div id="lv-tasks"></div><div class="foot">Source: <a href="/files/${E}/run-stats.json">run-stats.json</a> · <a href="/files/${E}/loop/loop-log.tsv">loop-log.tsv</a></div></div>
        <div class="card"><h3>Tokens generated per Pi session</h3><p class="sub">Output tokens, thinking included, in time order. Hover for duration and tool calls.</p><div id="lv-sess"></div><div class="foot">Recomputed from Pi's session files by <a href="/files/benchmarks/pi-pagoda/collect.py">collect.py</a></div></div>
      </div>
      <div class="note" style="margin-top:18px"><b>What the checks prove.</b> The final session re-ran all 11 acceptance checks (<a href="/files/${E}/loop/goal-met.md">goal-met.md</a>): 11 review views with no console errors at 60 fps, and the scene's own counts met (a 325,000 m² tank behind a 9.7 m bund, 24 paddy plots, 15 houses, a 36 m dagoba, 6 buffalo, 10 egrets). Its <a href="/files/${E}/loop/check-scene.mjs">scene check</a> builds three seeds and finds no object more than 0.1 m off the ground and none standing in the water, the dagoba in view at 8 of 10 points on the walk path, and the walker, egrets and water all moving. A <a href="/files/${E}/loop/check-controls.mjs">controls check</a> drives all 16 panel controls through the page, 16/16.</div>
      <div class="note" style="margin-top:12px"><b>What the screenshots show.</b> The model scored itself 4 of 5 on every rubric line. By eye, the tank, the dagoba and the night and Poya views earn it: the dagoba has the right bubble shape and spire, the water reflects the far shore and the moon, and the lamps light the courtyard at dusk. The landscape does not quite: the dry zone reads as open grassland with scattered trees, the paddy is a regular grid of rectangles where real terraces follow the contours, from the bund the dagoba is a speck on the far shore, and the walk view shows the bund's side as a flat tan slab. Compared with the <a href="/coast-road">coast road</a> (the same model, 4.9 h) this brief was more about place than motion.</div>
      <div class="section-h"><h2>Final screenshots</h2><a href="/files/${E}/shots/">All files →</a></div>
      <div class="figs">${shots.map(f => { const n = f.split('/').pop().slice(0, -4); return `<a class="card fig" href="/files/${esc(f)}"><img src="/raw/${esc(f)}" alt="${esc(CAP[n] || n)}" loading="lazy"><span class="figcap">${esc(CAP[n] || n)}</span></a>`; }).join('')}</div>
      <div class="section-h"><h2>How the loop works</h2><a href="/doc/loop-templates-pi-goal-loop-readme">The pi goal loop template →</a></div>
      <div class="doccards">
        <a class="doccard" href="/files/${E}/loop/project.md"><b>project.md</b><span>The brief, 11 acceptance checks and the rubric</span></a>
        <a class="doccard" href="/files/${E}/loop/tasks.md"><b>tasks.md</b><span>18 tasks with Done-when lines, final state</span></a>
        <a class="doccard" href="/files/${E}/loop/AGENTS.md"><b>AGENTS.md</b><span>Working rules: one task per session, never ask</span></a>
        <a class="doccard" href="/files/${E}/loop/decisions.md"><b>decisions.md</b><span>Every call the model made on its own, with a reason</span></a>
        <a class="doccard" href="/files/${E}/loop/check-scene.mjs"><b>check-scene.mjs</b><span>The model's own check: ground, water, sight lines, motion</span></a>
        <a class="doccard" href="/files/${E}/loop/goal-loop.ts"><b>goal-loop.ts</b><span>Pi extension: task_complete starts a fresh session</span></a>
      </div>
      <p class="sub" style="color:var(--ink-2);margin:14px 0 0">The live scene is the run's final commit ${gh ? `<a class="mono" href="${gh}/commit/${esc(demo.commit)}" target="_blank" rel="noopener">${esc(demo.commit)}</a> of <a href="${gh}" target="_blank" rel="noopener">${esc(demo.repo)}</a>` : `<span class="mono">${esc(demo.commit)}</span>`}, served unchanged (${demo.files} files, three.js r187 vendored).</p>
      ${footer()}</div>`;
    const tTip = t => tipRows(t.task, [['minutes', fmt(t.minutes, 1)], ['finished', (t.end || '').slice(11, 16) + ' UTC'], ['partial hand-offs', t.partials ? String(t.partials) : null], ['summary', (t.summary || '').slice(0, 260) + ((t.summary || '').length > 260 ? '…' : '')]]);
    hbar($('#lv-tasks'), T.map(t => ({ label: t.task, value: t.minutes, text: fmt(t.minutes, 0) + ' min', tip: tTip(t) })), { labW: 60, rowH: 20, dec: 0 });
    hbar($('#lv-sess'), R.per_session.map((s, i) => ({ label: `${i + 1} · ${s.start.slice(11, 16)}`, value: s.output_tokens, text: fmt(s.output_tokens / 1000, 0) + 'K',
      tip: tipRows(`Session ${i + 1}`, [['started', s.start.slice(11, 16) + ' UTC'], ['minutes', fmt(s.minutes, 0)], ['tokens generated', fmtInt(s.output_tokens)], ['tool calls', String(s.tool_calls)], ['compactions', s.compactions ? String(s.compactions) : null]]) })),
      { labW: 90, rowH: 16, tickFmt: v => fmtInt(v / 1000) + 'K' });
    $('#demo-run').addEventListener('click', () => {
      $('#demo-frame').innerHTML = `<iframe src="${esc(demo.url)}" title="Lanka Village, live" allow="fullscreen" loading="eager"></iframe>`;
    });
  }

  // ------------------------------------------------------------------ airport diorama demo (Pi + Qwen4-35B-A3B, unattended)
  function airportPage() {
    setTitle('Airport diorama demo');
    const demo = (D.m.demos || []).find(d => d.id === 'airport');
    const R = demo?.stats;
    if (!demo || !R) { app.innerHTML = `<div class="wrap"><div class="empty">The demo was not part of this build.</div></div>`; return; }
    const E = 'benchmarks/pi-airport-diorama';
    const ORDER = ['hero-sunset', 'apron-sunset', 'runway-landing', 'cutaway', 'tower', 'hero-day', 'apron-day', 'cutaway-day', 'orbit-sunset', 'top', 'free', 'ui-panel'];
    const CAP = { 'hero-sunset': 'Hero camera at sunset: the whole island, cut faces and tilt-shift focus',
      'apron-sunset': 'Apron at sunset: piers, docked jet bridges, baggage trains and the tower',
      'runway-landing': 'Runway camera: a jet at touchdown on 09L',
      cutaway: 'Cutaway at sunset: soil strata, utility pipes, the underground rail station and train',
      tower: 'From the tower cab over the airfield', 'hero-day': 'Hero camera, daylight: the same island with the light toggled',
      'apron-day': 'Apron by day', 'cutaway-day': 'Cutaway by day', 'orbit-sunset': 'Orbit camera, three-eighths of the way round',
      top: 'Plan view: runways, taxiways, terminal, cargo, fuel farm and landside', free: 'Free camera',
      'ui-panel': 'Controls panel: sunset/day, cameras, orbit, ops speed, toggles, quality' };
    const shots = D.files.filter(f => f.p.startsWith(E + '/shots/') && f.p.endsWith('.jpg')).map(f => f.p)
      .sort((a, b) => ORDER.indexOf(a.split('/').pop().slice(0, -4)) - ORDER.indexOf(b.split('/').pop().slice(0, -4)));
    const hrs = Math.floor(R.wall_hours), mins = Math.round((R.wall_hours - hrs) * 60);
    const gh = demo.repo ? `https://github.com/${esc(demo.repo)}` : null;
    const T = R.tasks.filter(t => t.minutes != null);
    const parts = R.tasks.reduce((n, t) => n + (t.partials || 0), 0);
    app.innerHTML = `<div class="wrap">
      <div class="page-h"><div class="eyebrow">Demo · Pi coding agent · Qwen4-35B-A3B UD-Q6_K_XL</div><h1>Qwen4-35B-A3B built a miniature airport, unattended, in ${hrs} h ${mins} min</h1>
      <p>Skyharbour International, a made-up airport on a floating cutaway island against a dark background, seen from a three-quarter overhead camera at sunset, with a daylight toggle. The Pi coding agent ran <a href="/model/qwen4-35B-A3B-UD-Q6_K_XL">Qwen4-35B-A3B</a> from the llama.cpp router and built it in Three.js from a written brief: two 3,400 m runways with ICAO markings and light sets, a 16-gate terminal with docked jet bridges, a 92 m tower, hangars, cargo, a fuel farm and a radar, 24 aircraft of six invented types in invented liveries, scheduled landings, takeoffs, taxiing and a pushback, 133 ground vehicles, and the cut sides showing soil strata, a baggage tunnel, an underground rail station and utility pipes. ${R.tasks.length} tasks over ${R.sessions} Pi sessions, handing off through a file; nobody reviewed code or answered questions. The model accepts images and looked at its own screenshots. Everything is generated in code: no downloaded models or textures. Evidence: <a href="/files/${E}/">${E}/</a>${gh ? ` · source: <a href="${gh}" target="_blank" rel="noopener">${esc(demo.repo)}</a>` : ''}.</p></div>
      <div class="demo-frame" id="demo-frame">
        <img src="/raw/${E}/shots/apron-sunset.jpg" alt="The apron at sunset: jets at the piers, jet bridges and baggage trains">
        <div class="demo-cta"><button class="btn primary" id="demo-run">▶ Run the live scene here</button><a class="btn" href="${esc(demo.url)}" target="_blank" rel="noopener">Open full screen ↗</a>${gh ? `<a class="btn" href="${gh}" target="_blank" rel="noopener">${GH} Source</a>` : ''}<span>WebGL2 · ${(demo.bytes / 1e6).toFixed(1)} MB · D sunset/day, keys 1-8 cameras, O orbit, Space pauses</span></div>
      </div>
      <div class="tiles">
        <div class="tile"><div class="v">${hrs}<small>h</small> ${mins}<small>min</small></div><div class="k">Wall clock, unattended</div><div class="s">${parts} partial hand-offs</div></div>
        <div class="tile"><div class="v">${R.tasks.length}<small>/ ${R.tasks.length}</small></div><div class="k">Tasks done</div><div class="s">${R.sessions} Pi sessions</div></div>
        <div class="tile"><div class="v">${fmtInt(R.tool_calls)}</div><div class="k">Tool calls</div><div class="s">${R.compactions} context compaction${R.compactions === 1 ? '' : 's'}</div></div>
        <div class="tile"><div class="v">${fmt(R.tokens.output / 1e3, 0)}<small>K</small></div><div class="k">Tokens generated</div><div class="s">${fmt((R.tokens.prompt_cached + R.tokens.prompt_uncached) / 1e6, 1)}M prompt, ${Math.round(100 * R.tokens.prompt_cached / (R.tokens.prompt_cached + R.tokens.prompt_uncached))}% cached</div></div>
        <div class="tile"><div class="v">57<small>fps</small></div><div class="k">Every review view, 1600x900</div><div class="s">at most 700 draw calls; 24 aircraft, 1,529 cars</div></div>
      </div>
      <div class="grid2">
        <div class="card"><h3>Minutes per task</h3><p class="sub">From the previous task's end to this one's <span class="mono">task_complete</span>. Hover for what the session did. T14 was split in two; T14a has no own end time.</p><div id="ap-tasks"></div><div class="foot">Source: <a href="/files/${E}/run-stats.json">run-stats.json</a> · <a href="/files/${E}/loop/loop-log.tsv">loop-log.tsv</a></div></div>
        <div class="card"><h3>Tokens generated per Pi session</h3><p class="sub">Output tokens, thinking included, in time order. Hover for duration and tool calls.</p><div id="ap-sess"></div><div class="foot">Recomputed from Pi's session files by <a href="/files/benchmarks/pi-pagoda/collect.py">collect.py</a></div></div>
      </div>
      <div class="note" style="margin-top:18px"><b>What the checks prove.</b> The final session re-ran all 11 acceptance checks (<a href="/files/${E}/loop/goal-met.md">goal-met.md</a>): 12 review views with no console errors at 57-59 fps, and the scene's own counts met (2 runways of 3,400 m, 16 gates with 16 jet bridges all docked, 24 aircraft of 6 types, 133 vehicles, 1,529 cars, a 92 m tower as the tallest object, 1,106 airport lights). Its <a href="/files/${E}/loop/check-scene.mjs">scene check</a> builds three seeds at seven points of the 600 s operations loop and finds no overlapping aircraft or vehicles, nothing off the ground and nothing outside the island; all eight slab corners stay in frame at eight orbit angles on a dark background; and over one loop it sees a touchdown (t = 28 s) and a liftoff (t = 296 s). A <a href="/files/${E}/loop/check-controls.mjs">controls check</a> drives all 14 panel controls through the page, 14/14.</div>
      <div class="note" style="margin-top:12px"><b>What the screenshots show.</b> The model scored itself 4 of 5 on every rubric line. The close views earn the most: the apron at sunset has lit pier glazing, jets at the gates with docked bridges and baggage trains, and the cutaway shows layered soil, pipes and a lit station with its train. The hero view, the shot the brief was about, is weaker: at that distance the island is mostly flat green with small grey buildings, the aircraft are specks, and the sunset reads as dim rather than golden. Photorealistic it is not; it is a tidy procedural model. Compared with the <a href="/lanka-village">Lanka village</a> (the same model, 5.3 h) this brief had more parts and more motion, and took 7 h.</div>
      <div class="section-h"><h2>Final screenshots</h2><a href="/files/${E}/shots/">All files →</a></div>
      <div class="figs">${shots.map(f => { const n = f.split('/').pop().slice(0, -4); return `<a class="card fig" href="/files/${esc(f)}"><img src="/raw/${esc(f)}" alt="${esc(CAP[n] || n)}" loading="lazy"><span class="figcap">${esc(CAP[n] || n)}</span></a>`; }).join('')}</div>
      <div class="section-h"><h2>How the loop works</h2><a href="/doc/loop-templates-pi-goal-loop-readme">The pi goal loop template →</a></div>
      <div class="doccards">
        <a class="doccard" href="/files/${E}/loop/project.md"><b>project.md</b><span>The brief, 11 acceptance checks and the rubric</span></a>
        <a class="doccard" href="/files/${E}/loop/tasks.md"><b>tasks.md</b><span>${R.tasks.length} tasks with Done-when lines, final state</span></a>
        <a class="doccard" href="/files/${E}/loop/AGENTS.md"><b>AGENTS.md</b><span>Working rules: one task per session, never ask</span></a>
        <a class="doccard" href="/files/${E}/loop/decisions.md"><b>decisions.md</b><span>Every call the model made on its own, with a reason</span></a>
        <a class="doccard" href="/files/${E}/loop/check-scene.mjs"><b>check-scene.mjs</b><span>The model's own check: overlaps, ground, framing, operations</span></a>
        <a class="doccard" href="/files/${E}/loop/goal-loop.ts"><b>goal-loop.ts</b><span>Pi extension: task_complete starts a fresh session</span></a>
      </div>
      <p class="sub" style="color:var(--ink-2);margin:14px 0 0">The live scene is the run's final commit ${gh ? `<a class="mono" href="${gh}/commit/${esc(demo.commit)}" target="_blank" rel="noopener">${esc(demo.commit)}</a> of <a href="${gh}" target="_blank" rel="noopener">${esc(demo.repo)}</a>` : `<span class="mono">${esc(demo.commit)}</span>`}, served unchanged (${demo.files} files, three.js r187 vendored).</p>
      ${footer()}</div>`;
    const tTip = t => tipRows(t.task, [['minutes', fmt(t.minutes, 1)], ['finished', (t.end || '').slice(11, 16) + ' UTC'], ['partial hand-offs', t.partials ? String(t.partials) : null], ['summary', (t.summary || '').slice(0, 260) + ((t.summary || '').length > 260 ? '…' : '')]]);
    hbar($('#ap-tasks'), T.map(t => ({ label: t.task, value: t.minutes, text: fmt(t.minutes, 0) + ' min', tip: tTip(t) })), { labW: 60, rowH: 20, dec: 0 });
    hbar($('#ap-sess'), R.per_session.map((s, i) => ({ label: `${i + 1} · ${s.start.slice(11, 16)}`, value: s.output_tokens, text: fmt(s.output_tokens / 1000, 0) + 'K',
      tip: tipRows(`Session ${i + 1}`, [['started', s.start.slice(11, 16) + ' UTC'], ['minutes', fmt(s.minutes, 0)], ['tokens generated', fmtInt(s.output_tokens)], ['tool calls', String(s.tool_calls)], ['compactions', s.compactions ? String(s.compactions) : null]]) })),
      { labW: 90, rowH: 16, tickFmt: v => fmtInt(v / 1000) + 'K' });
    $('#demo-run').addEventListener('click', () => {
      $('#demo-frame').innerHTML = `<iframe src="${esc(demo.url)}" title="Skyharbour airport, live" allow="fullscreen" loading="eager"></iframe>`;
    });
  }

  // ------------------------------------------------------------------ masked warrior (TRELLIS.2 + MPFB + Blender scripts)
  function warriorPage() {
    setTitle('Masked warrior in 3D');
    const demo = (D.m.demos || []).find(d => d.id === 'warrior');
    if (!demo) { app.innerHTML = `<div class="wrap"><div class="empty">The figure was not part of this build.</div></div>`; return; }
    app.innerHTML = `<div class="wrap">
      <div class="page-h"><div class="eyebrow">3D · TRELLIS.2 · MPFB · Blender</div><h1>From one painting to a 3D warrior you can turn around</h1>
      <p>Drag to turn it, scroll or pinch to zoom. Turn it fast and the skirt and hair swing out; press Wind for a strong wind. It started as a single painting of a masked warrior, seen from the front only. The figure here has a full skeleton, so it can be posed, and it stands in an 8-second idle loop: it breathes, shifts its weight, looks around and keeps both hands on the sword. The hair and cloth are not part of that loop: they are worked out live in your browser.</p></div>
      <div class="demo-frame figure"><iframe src="${esc(demo.url)}" title="Masked warrior, 3D figure you can turn" allow="fullscreen"></iframe></div>
      <p class="sub" style="color:var(--ink-2);margin:10px 0 18px"><a href="${esc(demo.url)}" target="_blank" rel="noopener">Open full screen ↗</a> · 8 MB, or about 4.5 MB on phones and tablets · needs WebGL</p>
      <div class="tiles">
        <div class="tile"><div class="v">19</div><div class="k">Separate pieces</div><div class="s">body, mask, hair, armour, belts, jewels, cloth, sword</div></div>
        <div class="tile"><div class="v">1.55<small>M</small></div><div class="k">Triangles in the full model</div><div class="s">0.58M here, plus 3,400 strands of hair</div></div>
        <div class="tile"><div class="v">52</div><div class="k">Bones</div><div class="s">plus 224 here in the skirt</div></div>
        <div class="tile"><div class="v">8<small>MB</small></div><div class="k">Download</div><div class="s">strands and physics included</div></div>
      </div>
      <div class="section-h"><h2>How it was made</h2></div>
      <ol>
        <li><b>A first figure from the picture.</b> <a href="https://github.com/microsoft/TRELLIS.2" target="_blank" rel="noopener">TRELLIS.2</a> turned the painting into a 3D figure on the Radeon AI PRO R9700, in about a minute and a half. It got the pose and the proportions right, but it was one solid, blurry lump: nothing could move, and the carving on the mask and armour was mush.</li>
        <li><b>A real body inside it.</b> <a href="https://static.makehumancommunity.org/mpfb.html" target="_blank" rel="noopener">MPFB</a>, a Blender add-on, gives a human body with a skeleton. That body was posed and shaped to fit the first figure. The skirt, the hair and the sword were cut from the first figure and tied to the bones.</li>
        <li><b>The costume rebuilt.</b> The mask with its crown of five cobras, the breastplate, shoulder guards, bracers, belts, buckle and jewels were made again as clean shapes, measured from the painting. Muscles, tendons and veins were added to the skin.</li>
        <li><b>The idle loop.</b> Feet and hands are held in place by calculation, so nothing slides: over the whole loop the feet stay within about 1 mm of their place, and the left hand within 0.4 mm of its grip.</li>
        <li><b>Cloth that hangs.</b> The skirt hangs on 28 chains of points tied into a ring that can fold but not stretch. Air drag and friction inside the cloth stop it from bouncing: an earlier version was held in shape by springs, and it wobbled like jelly. Whatever still ends up inside a leg is pushed back out by the graphics card.</li>
        <li><b>Hair, strand by strand.</b> The first figure's hair was one solid lump, so it was removed. In its place 3,400 thin strands grow from the scalp (fewer on phones). 140 guide strands are simulated one by one, collide with the shoulders, armour and mask, and each drawn strand follows the guides nearest its root. Hair and cloth together take about 1 ms a frame on this PC.</li>
      </ol>
      <p>Every step is a script, written by Claude Code and run in Blender without opening its window. None of the local models on this site took part. No part was sculpted by hand.</p>
      <div class="note" style="margin-top:18px"><b>What is still rough.</b> The gold is cleaner than the worn metal in the painting. The back of the crown and ears is made up, because the painting only shows the front. The sword and the skirt's gold borders still come from the first figure and look soft up close. There is no face behind the mask. The cloth doesn't feel itself, so folds can pass through each other in a strong wind, and strands of hair pass through each other.</div>
      <p class="sub" style="color:var(--ink-2);margin:14px 0 0">Shown with <a href="https://threejs.org" target="_blank" rel="noopener">three.js</a> r187. Body and skin texture from the MakeHuman project.</p>
      ${footer()}</div>`;
  }

  // ------------------------------------------------------------------ 3D characters (character-maker/)
  function charactersPage(id) {
    setTitle('3D characters from one picture');
    const demo = (D.m.demos || []).find(d => d.id === 'characters'), M = D.m.characters;
    if (!demo || !M) { app.innerHTML = `<div class="wrap"><div class="empty">The characters were not part of this build.</div></div>`; return; }
    const who = M.characters.find(c => c.id === id) || M.characters[0], url = `${demo.url}?c=${who.id}`, sum = k => M.characters.reduce((n, c) => n + c[k], 0);
    const mins = Object.values(M.steps).map(s => Object.values(s).reduce((a, b) => a + b, 0) / 60), cm = v => v < 10 ? fmt(v, 1) : Math.round(v);
    const names = { figure: 'The 3D shape (TRELLIS.2)', look: 'Character and joints (Qwen4)', fit: 'Skeleton inside it', label: 'Naming the parts (Qwen4)', costume: 'Costume pieces (Qwen4)', hair: 'Hair', rig: 'Cloth and idle loop' };
    app.innerHTML = `<div class="wrap">
      <div class="page-h"><div class="eyebrow">3D · TRELLIS.2 · Qwen4 · Blender</div><h1>One picture in, a 3D character out</h1>
      <p>Each of these was made from a single picture by one command on this PC. Drag to turn, scroll or pinch to zoom, and press Wind. TRELLIS.2 makes the shape; a local Qwen4-35B-A3B works out what the character is, where the joints are and what every part is called.</p></div>
      <nav class="pick" aria-label="Characters">${M.characters.map(c => `<a href="/characters/${c.id}"${c === who ? ' aria-current="true"' : ''}><img src="/media/characters/${c.id}/poster.jpg" alt=""><span>${esc(c.name)}</span></a>`).join('')}</nav>
      <div class="demo-frame figure"><iframe src="${esc(url)}" title="${esc(who.name)}, 3D figure you can turn" allow="fullscreen"></iframe></div>
      <p class="sub" style="color:var(--ink-2);margin:10px 0 18px"><a href="${esc(url)}" target="_blank" rel="noopener">Open full screen ↗</a> · 4 to 9 MB each, 2 to 5 MB on phones and tablets · needs WebGL · <a href="/doc/character-maker">How it works, and what goes wrong →</a></p>
      <div class="tiles">
        <div class="tile"><div class="v">${Math.round(Math.min(...mins))}–${Math.round(Math.max(...mins))}<small>min</small></div><div class="k">Picture to web page</div><div class="s">over 40% of it on costume pieces; the face step, added later, takes 1.5 more</div></div>
        <div class="tile"><div class="v">${fmt(M.joints_cm.median, 1)}<small>cm</small></div><div class="k">Joints off by</div><div class="s">middle case; worst ${fmt(M.joints_cm.worst, 1)} cm</div></div>
        <div class="tile"><div class="v">${Math.round(M.labels_pct.same_as_by_hand)}<small>%</small></div><div class="k">Surface named as by hand</div><div class="s">on the warrior</div></div>
        <div class="tile"><div class="v">${sum('made')} of ${sum('tried')}</div><div class="k">New costume pieces kept</div><div class="s">the rest lost to the original</div></div>
      </div>
      <div class="card" style="margin-top:18px"><h3>Where the time goes</h3><p class="sub">Seconds per step, mean of the viking and the hunter, before the face step (88 s on the hunter) was added.</p><div id="c-char"></div></div>
      <div class="section-h"><h2>Cloth and costume</h2></div>
      <div class="tbl"><table><thead><tr><th>Character</th><th>Costume pieces by Qwen4</th><th class="n">Cloth off its shape at rest</th><th class="n">Swings in wind</th></tr></thead><tbody>
      ${M.characters.map(c => `<tr><td>${esc(c.name)}</td><td>${c.made} of ${c.tried} kept${c.kept.length ? ': ' + esc(c.kept.join(', ')) : ''}</td>${c.cloth ? `<td class="n">${cm(c.cloth.rest_worst_cm)} cm at most</td><td class="n">${cm(c.cloth.wind_cm)} cm</td>` : '<td class="n na">nothing swings</td><td class="n na">–</td>'}</tr>`).join('')}
      </tbody></table></div>
      <div class="note" style="margin-top:18px"><b>What is still rough.</b> Backs and sides are softer than the side the picture shows. The traveller’s face stays soft, because the picture shows it from the side; the hem is ragged, and the viking’s cloak shows a dark fold in a storm with a fast spin. No run has gone from start to finish untouched yet: the hunter needed fixes to the scripts on the way.</div>
      <div class="note" style="margin-top:12px"><b>New faces.</b> The viking, traveller and hunter now carry the colours of their pictures on the front, and eyes that blink and glance about. The masked warrior is the version from before that step. <a href="/doc/character-maker">How it is done →</a></div>
      <p class="sub" style="color:var(--ink-2);margin:14px 0 0">The viking, traveller and hunter come from example pictures that ship with <a href="https://github.com/microsoft/TRELLIS.2" target="_blank" rel="noopener">TRELLIS.2</a>. The masked warrior here is the automatic one; <a href="/warrior">the version rebuilt piece by piece</a> looks better. Shown with <a href="https://threejs.org" target="_blank" rel="noopener">three.js</a>.</p>
      ${footer()}</div>`;
    const S = Object.values(M.steps); hbar($('#c-char'), Object.entries(names).map(([k, label]) => { const v = S.reduce((a, s) => a + s[k], 0) / S.length; return { label, value: v, text: Math.round(v) + ' s', href: '/doc/character-maker', tip: tipRows(label, Object.entries(M.steps).map(([n, s]) => [n, s[k] + ' s'])) }; }), { title: 'seconds', max: 300, step: 60, labW: 210 });
  }

  // ------------------------------------------------------------------ strata
  function strataPage() {
    setTitle('Strata');
    const S = D.m.strata || { tuning: [], cards: [], modes: [], adapt: [] };
    const cq = D.m.code.filter(r => r.model.endsWith('-strata') && r.total === 50).sort((a, b) => b.pass - a.pass);
    const avg = a => a.length ? a.reduce((x, y) => x + y, 0) / a.length : null;
    const base = S.tuning.find(a => a.arm === 'base');
    const prod = S.tuning.find(a => a.arm === 'pw2+trim');
    const ABS = D.m.engineab || [], AB_TASKS = ['code', 'prose', 'explain'];
    const AB = ABS.find(x => x.dir.includes('qwen36')), ABI = ABS.find(x => x.dir.includes('inkling'));
    // one engine A/B section: generation, prompt reading at depth, generation at depth (engine-ab.py rows)
    const abHtml = (ab, id, title, sub, dl) => ab ? `<div class="section-h"><h2>${title}</h2><a href="/files/${esc(ab.dir)}/README.md">README →</a></div>
      <p class="sub" style="color:var(--ink-2);margin:-6px 0 12px">${sub}</p>
      <div class="grid2">
        <div class="card"><h3>Generation, empty context</h3><p class="sub">Up to 1,024 tokens per prompt, 3 repetitions (tok/s).</p><div class="legend">${AB_TASKS.map((k, i) => `<span><i style="background:var(--s${i + 1})"></i>${k}</span>`).join('')}</div><div id="${id}-gen"></div></div>
        <div class="card"><h3>Prompt reading at depth</h3><p class="sub">Wikitext prompt of ${dl[0]} or ${dl[1]} tokens, time to first token (tok/s).</p><div class="legend"><span><i style="background:var(--s1)"></i>${dl[0]}</span><span><i style="background:var(--s2)"></i>${dl[1]}</span></div><div id="${id}-pp"></div></div>
      </div>
      <div class="card" style="margin-top:16px"><h3>Generation at depth</h3><p class="sub">The 256-token answer after the ${dl[0]} or ${dl[1]} prompt (tok/s).</p><div class="legend"><span><i style="background:var(--s1)"></i>${dl[0]}</span><span><i style="background:var(--s2)"></i>${dl[1]}</span></div><div id="${id}-tg"></div></div>` : '';
    const abCharts = (ab, id) => {
      if (!ab) return;
      const tip = a => tipRows(a.name, [...AB_TASKS.map(t => [t, fmt(a.gen[t], 1) + ' tok/s']), ...Object.entries(a.depth).flatMap(([d, v]) => [[`${fmtInt(+d)} prefill`, `${fmtInt(Math.round(v.pp))} tok/s (${fmt(v.ttft, 1)} s)`], [`${fmtInt(+d)} decode`, fmt(v.tg, 1) + ' tok/s']]), ['peak VRAM', a.vram]]);
      const grouped = (keys, val) => ab.arms.flatMap(a => keys.map((k, i) => ({ label: i === 0 ? a.name : '', value: val(a, k), cls: COLCLS[i], href: fileHref(ab.path), tip: tip(a) })));
      hbar($(`#${id}-gen`), grouped(AB_TASKS, (a, k) => a.gen[k]), { labW: 200, rowH: 18 });
      hbar($(`#${id}-pp`), grouped(['32000', '120000'], (a, k) => a.depth[k]?.pp), { labW: 200, rowH: 18, dec: 0 });
      hbar($(`#${id}-tg`), grouped(['32000', '120000'], (a, k) => a.depth[k]?.tg), { labW: 200, rowH: 18 });
    };
    app.innerHTML = `<div class="wrap">
      <div class="page-h"><div class="eyebrow">Separate inference engine</div><h1>Strata: Qwen3.8-Flash-Next</h1>
      <p>Strata is an engine built only for Qwen3.8-Flash-Next: the hottest experts stay on the GPUs, the rest in RAM, the per-layer n-gram table on the SSD. These are its own measurements: a settings sweep, one card against two, and per-task expert-cache profiles. Strata also runs Qwen3.6-35B-A3B and Inkling-2-Mini on their own engine paths; both are measured against llama.cpp at the bottom of this page. Write-up: <a href="/doc/strata">strata.md</a> · evidence: <a href="/files/benchmarks/strata-tuning/">strata-tuning/</a>, <a href="/files/benchmarks/strata-expert-modes/">strata-expert-modes/</a>.</p></div>
      <div class="tiles">
        <div class="tile"><div class="v">${prod ? fmt(prod.decode, 1) : '—'}<small>tok/s</small></div><div class="k">Generation, production config</div><div class="s">${prod && base ? `+${fmt((prod.decode / base.decode - 1) * 100, 1)}% over defaults (${fmt(base.decode, 1)})` : ''}</div></div>
        <div class="tile"><div class="v">${prod ? fmtInt(Math.round(prod.prefill)) : '—'}<small>tok/s</small></div><div class="k">Prompt reading, cold 29K</div><div class="s">${prod && base ? `${fmt((prod.prefill / base.prefill - 1) * 100, 1)}% vs defaults` : ''}</div></div>
        <div class="tile"><div class="v">${prod ? fmt(avg(prod.code), 0) : '—'}<small>tok/s</small></div><div class="k">Code answers (mean of 3)</div><div class="s">prose ${prod ? fmt(avg(prod.prose), 0) : '—'} tok/s</div></div>
        <div class="tile"><div class="v">${cq[0] ? cq[0].pass : '—'}<small>/ 50</small></div><div class="k">Best code-quality run</div><div class="s">${esc(cq[0]?.label || '')}</div></div>
      </div>
      <div class="section-h"><h2>Settings sweep (2026-10-12)</h2><a href="/files/benchmarks/strata-tuning/README.md">README →</a></div>
      <div class="grid2">
        <div class="card"><h3>Generation by setting</h3><p class="sub">6 fresh prompts (3 code, 3 prose), temp 0, 1,000 tokens; all generated tokens over all generation time. A fresh server per setting.</p><div id="s-dec"></div><div class="foot">Darker bars: defaults and the chosen production config.</div></div>
        <div class="card"><h3>Prompt reading by setting</h3><p class="sub">One cold 29,408-token prompt, the size of Claude Code's first turn (tok/s).</p><div id="s-pre"></div><div class="foot">Defaults ran first and last: drift under 0.3%.</div></div>
      </div>
      <div id="s-tbl"></div>
      <div class="section-h"><h2>One card or two (2026-10-16)</h2></div>
      <div class="grid2">
        <div class="card"><h3>Generation</h3><p class="sub">Same prompts and method, 200K context. R9700 alone runs without the two split-only settings.</p><div id="s-cards"></div></div>
        <div class="card"><h3>Code vs prose answers</h3><p class="sub">Mean tok/s of the 3 code and 3 prose prompts.</p><div class="legend"><span><i style="background:var(--s1)"></i>code</span><span><i style="background:var(--s2)"></i>prose</span></div><div id="s-cp"></div></div>
      </div>
      <div class="section-h"><h2>Expert-cache "modes"</h2><a href="/files/benchmarks/strata-expert-modes/README.md">README →</a></div>
      <p class="sub" style="color:var(--ink-2);margin:-6px 0 12px">The R9700 alone (64% of expert pairs fit). Each profile seeds the cache and pins it; 6 held-out test prompts per domain, 400 tokens. Cells: generation tok/s, share of expert lookups served from VRAM.</p>
      <div id="s-modes"></div>
      ${S.adapt.length ? `<div class="card" style="margin-top:16px"><h3>Switching domains mid-session</h3><p class="sub">12 requests in a row with Strata's adaptive tier on: the cache follows the conversation.</p><div id="s-adapt"></div></div>` : ''}
      <div class="section-h"><h2>Code quality on Strata (${cq.length} runs)</h2><a href="/code">Task matrix →</a></div>
      <div class="card"><div id="s-cq"></div></div>
      ${abHtml(AB, 's-ab', 'Qwen3.6-35B-A3B: Strata against llama.cpp (2026-11-15)', 'The same Unsloth MTP GGUFs on both engines, 128K context, greedy, thinking off, penalties off, timed on the client; medians. Strata runs on the R9700 alone (its Qwen3.6 path has no card split), llama.cpp on both cards. Strata Q6 did not load: its experts do not fit the R9700, and the RAM copy it falls back to swapped 27 GB on this 31 GB box.', ['32K', '120K'])}
      ${abHtml(ABI, 's-abi', 'Inkling-2-Mini: Strata against llama.cpp (2026-11-23, last four arms 2026-11-28)', 'The same Unsloth UD-Q8_K_XL GGUF on both engines (plus Strata\'s own SQ-20 pack), R9700 alone, 128K context, timed on the client; medians. Strata is 17-33% faster except 125K decode, where they meet; its DSpark drafter pays only on code. But Strata starts every reply without Inkling\'s short think, and that alone took refusals of a harmless story prompt from 0 to 6 of 10 (see the README). The last two bars are the 2026-11-28 re-run: Strata 0.2.22 is unchanged from 0.2.20, and the branch rebased onto upstream generates about 10% slower than Strata in an empty context, down from 14%. With the depth-mix fix the router reads prompts faster than Strata at both depths; plain upstream at the same -ub 512 fits in 3.4 GB less but generates at 39 tok/s.', ['33K', '125K'])}
      ${footer()}</div>`;
    abCharts(AB, 's-ab');
    abCharts(ABI, 's-abi');

    const hiArm = a => a.arm === 'base' || a.arm === 'pw2+trim';
    const tipArm = a => tipRows(a.label, [['generation', fmt(a.decode, 1) + ' tok/s'], ['prefill', fmtInt(Math.round(a.prefill)) + ' tok/s'], ['code prompts', a.code.map(x => fmt(x, 0)).join(' / ')], ['prose prompts', a.prose.map(x => fmt(x, 0)).join(' / ')], ['VRAM hit rate', a.hit != null ? a.hit + '%' : null], ['load', a.load_s + ' s']]);
    const dec = [...S.tuning].sort((a, b) => b.decode - a.decode);
    hbar($('#s-dec'), dec.map(a => ({ label: a.label, value: a.decode, dim: !hiArm(a), href: fileHref(a.path), tip: tipArm(a) })), { labW: 220, max: 110, step: 20 });
    const pre = [...S.tuning].sort((a, b) => b.prefill - a.prefill);
    hbar($('#s-pre'), pre.map(a => ({ label: a.label, value: a.prefill, text: fmtInt(Math.round(a.prefill)), dim: !hiArm(a), href: fileHref(a.path), tip: tipArm(a) })), { labW: 220, max: 2000, step: 500 });
    sortableTable($('#s-tbl'), [
      { key: 'label', label: 'Setting', html: a => `${hiArm(a) ? '<b>' : ''}${esc(a.label)}${hiArm(a) ? '</b>' : ''}` },
      { key: 'prefill', label: 'Prefill tok/s', n: 1, html: a => fmtInt(Math.round(a.prefill)) + (base && a !== base ? ` <span class="pill">${a.prefill >= base.prefill ? '+' : ''}${fmt((a.prefill / base.prefill - 1) * 100, 0)}%</span>` : '') },
      { key: 'decode', label: 'Generation tok/s', n: 1, html: a => fmt(a.decode, 1) + (base && a !== base ? ` <span class="pill">${a.decode >= base.decode ? '+' : ''}${fmt((a.decode / base.decode - 1) * 100, 1)}%</span>` : '') },
      { key: 'code', label: 'Code ×3', sort: a => avg(a.code), html: a => `<span class="mono">${a.code.map(x => fmt(x, 0)).join(' / ')}</span>` },
      { key: 'prose', label: 'Prose ×3', sort: a => avg(a.prose), html: a => `<span class="mono">${a.prose.map(x => fmt(x, 0)).join(' / ')}</span>` },
      { key: 'hit', label: 'VRAM hits', n: 1, html: a => a.hit != null ? a.hit + '%' : '—' },
    ], S.tuning, { key: 'decode', dir: 'desc' });
    hbar($('#s-cards'), S.cards.map(a => ({ label: a.label, value: a.decode, href: fileHref(a.path), tip: tipArm(a), cls: a.arm.startsWith('r9700') ? 'alt' : '' })), { labW: 190, max: 110, step: 20 });
    const cp = $('#s-cp');
    const cpRows = [];
    for (const a of S.cards) { cpRows.push({ label: a.label + ' · code', value: avg(a.code), tip: tipArm(a) }); cpRows.push({ label: a.label + ' · prose', value: avg(a.prose), cls: 'alt', tip: tipArm(a) }); }
    hbar(cp, cpRows, { labW: 230, max: 150, step: 25 });

    const profs = [...new Set(S.modes.map(m => m.profile))], doms = [...new Set(S.modes.map(m => m.domain))];
    const mx = Math.max(...S.modes.map(m => m.tok_s));
    $('#s-modes').innerHTML = S.modes.length ? `<div class="tbl heat"><table><thead><tr><th>Profile ↓ / test domain →</th>${doms.map(d => `<th style="text-align:center">${esc(d)}</th>`).join('')}</tr></thead><tbody>${profs.map(p => `<tr><td class="run"><b>${esc(p)}</b><small>${p === 'shipped' ? "Strata's general profile" : `built from ${esc(p)} routing`}</small></td>${doms.map(d => { const m = S.modes.find(x => x.profile === p && x.domain === d); if (!m) return '<td class="c l0">—</td>'; const l = Math.max(1, Math.min(6, Math.round(m.tok_s / mx * 6))); return `<td class="c l${l}" data-tip="${esc(JSON.stringify(m))}">${fmt(m.tok_s, 1)} tok/s<br><small>${m.hit}% VRAM</small></td>`; }).join('')}</tr>`).join('')}</tbody></table></div>` : '<div class="empty">No expert-mode results.</div>';
    bindTips($('#s-modes'), s => { const m = JSON.parse(s); return tipRows(`${m.profile} profile · ${m.domain} prompts`, [['generation', m.tok_s + ' tok/s'], ['expert lookups in VRAM', m.hit + '%'], ['SSD read / request', m.ssd_mb + ' MB']]); });
    if (S.adapt.length) {
      const rows = [];
      for (const a of S.adapt) for (const r of a.runs) rows.push({ label: `${a.seq} #${r.i} (${r.domain})`, value: r.tok_s, cls: r.domain === 'code' ? '' : 'alt', tip: tipRows(`${a.seq}, request ${r.i}`, [['domain', r.domain], ['generation', r.tok_s + ' tok/s'], ['VRAM hits', r.hit + '%']]) });
      $('#s-adapt').insertAdjacentHTML('beforebegin', '<div class="legend"><span><i style="background:var(--s1)"></i>code prompt</span><span><i style="background:var(--s2)"></i>other domain</span></div>');
      hbar($('#s-adapt'), rows, { labW: 240, rowH: 20, max: 130, step: 25 });
    }
    hbar($('#s-cq'), cq.map(r => ({ label: `${r.model.replace('qwen3.8-flash-next-', '')} · ${r.label.replace(/^qwen3\.8-flash-next-[^-]+(-[^-]+)?-strata-?/, '') || 'baseline'}`, value: r.pass, text: `${r.pass}/50`, href: fileHref(r.path), dim: !cqCorrected(r), tip: tipRows(r.label, [['score', `${r.pass}/50`], ['clean tasks', `${r.clean}/7`], ['prompts', cqCorrected(r) ? 'corrected' : 'old (≤2 low)'], ...r.tasks.map(t => [t.task, `${t.pass}/${t.total}`])]) })), { labW: 300, max: 50, step: 10 });
  }

  // ------------------------------------------------------------------ files
  function buildTree() {
    const root = { dirs: {}, files: [] };
    for (const f of D.files) {
      const parts = f.p.split('/'); let n = root;
      for (const p of parts.slice(0, -1)) n = n.dirs[p] ??= { dirs: {}, files: [] };
      n.files.push(f);
    }
    return root;
  }
  let TREE = null, viewTok = 0;
  function treeHtml(n, prefix, open) {
    let s = '';
    for (const [name, d] of Object.entries(n.dirs).sort((a, b) => a[0].localeCompare(b[0], undefined, { numeric: true }))) {
      const p = prefix + name + '/';
      s += `<details ${open.startsWith(p) ? 'open' : ''} data-p="${esc(p)}"><summary>${esc(name)}</summary><div class="kids">${treeHtml(d, p, open)}</div></details>`;
    }
    for (const f of [...n.files].sort((a, b) => a.p.localeCompare(b.p, undefined, { numeric: true }))) s += `<a href="${fileHref(f.p)}" data-p="${esc(f.p)}" title="${esc(f.p)}">${esc(f.p.split('/').pop())}</a>`;
    return s;
  }
  async function filesPage(path, same) {
    TREE ??= buildTree();
    const isDir = !path || path.endsWith('/');
    setTitle(path || 'Files');
    if (!same || !$('#tree')) {
      app.innerHTML = `<div class="files"><aside class="tree"><input type="search" id="tf" placeholder="Filter ${fmtInt(D.files.length)} files…"><div id="tree">${treeHtml(TREE, '', path)}</div></aside><section class="viewer" id="viewer"></section></div>`;
      $('#tf').oninput = e => {
        const q = e.target.value.toLowerCase();
        $$('#tree a').forEach(a => a.style.display = !q || a.dataset.p.toLowerCase().includes(q) ? '' : 'none');
        $$('#tree details').forEach(d => { const any = $$('a', d).some(a => a.style.display !== 'none'); d.style.display = any ? '' : 'none'; if (q) d.open = any; });
      };
    } else {
      $$('#tree details').forEach(d => { if (path.startsWith(d.dataset.p)) d.open = true; });
    }
    $$('#tree a.on').forEach(a => a.classList.remove('on'));
    const cur = $(`#tree a[data-p="${CSS.escape(path)}"]`); if (cur) { cur.classList.add('on'); cur.scrollIntoView({ block: 'nearest' }); }
    const v = $('#viewer'); v.scrollTop = 0;
    const crumbs = path.replace(/\/$/, '').split('/').filter(Boolean);
    const crumbHtml = `<a href="/files/">root</a>` + crumbs.map((c, i) => ` / ${i === crumbs.length - 1 && !isDir ? `<b>${esc(c)}</b>` : `<a href="/files/${esc(crumbs.slice(0, i + 1).join('/'))}/">${esc(c)}</a>`}`).join('');
    if (isDir) {
      let n = TREE; for (const c of crumbs) n = n?.dirs[c];
      if (!n) { v.innerHTML = `<div class="vhead"><div class="crumbs">${crumbHtml}</div></div><div class="empty">No such folder.</div>`; return; }
      const sub = Object.entries(n.dirs).sort((a, b) => a[0].localeCompare(b[0], undefined, { numeric: true }));
      const count = d => d.files.length + Object.values(d.dirs).reduce((a, x) => a + count(x), 0);
      const readme = n.files.find(f => /(^|\/)(README\.md|SUMMARY\.txt)$/.test(f.p));
      const mname = crumbs[0] === 'benchmarks' && crumbs.length === 2 ? crumbs[1] : null;
      const isModel = mname && models().some(m => m.model === mname);
      v.innerHTML = `<div class="vhead"><div class="crumbs">${crumbHtml}</div><div class="vmeta"><span class="pill">${sub.length} folders</span><span class="pill">${n.files.length} files</span><span class="sp">${isModel ? `<a class="btn" href="/model/${esc(mname)}">Model summary →</a>` : ''}${crumbs.length && projOf(path) && path !== projOf(path).prefix ? `<a class="btn" href="${esc(ghFile(path, true))}" target="_blank" rel="noopener">${GH} GitHub</a>` : ''}</span></div></div>
        <div class="vbody"><div class="wrapin">
        ${sub.length ? `<div class="tbl"><table class="dirlist"><thead><tr><th>Folder</th><th class="n">Files</th></tr></thead><tbody>${sub.map(([k, d]) => `<tr><td><a href="/files/${esc(path + k)}/">${esc(k)}/</a></td><td class="n">${count(d)}</td></tr>`).join('')}</tbody></table></div>` : ''}
        ${n.files.length ? fileTable(n.files) : ''}
        ${readme ? `<div class="card" style="margin-top:16px"><h3>${esc(readme.p.split('/').pop())}</h3><pre class="code wrap" id="rd"></pre></div>` : ''}
        </div></div>`;
      if (readme) { const t = await (await fetch('/raw/' + readme.p)).text(); const el = $('#rd'); if (el) el.innerHTML = lines(t); }
      return;
    }
    const f = D.files.find(x => x.p === path);
    if (!f) { v.innerHTML = `<div class="vhead"><div class="crumbs">${crumbHtml}</div></div><div class="empty">File not published.</div>`; return; }
    const ext = (path.match(/\.([a-z0-9]+)$/i)?.[1] || '').toLowerCase();
    const parsed = parsedFor(path);
    const doc = D.docs.find(d => d.path === path);
    v.innerHTML = `<div class="vhead"><div class="crumbs">${crumbHtml}</div><div class="vmeta">
      <span class="pill">${bytes(f.s)}</span>${Object.entries(f.h || {}).filter(([k]) => ['model', 'ctx', 'date', 'flags', 'base', 'build'].includes(k)).map(([k, x]) => `<span class="pill" title="${esc(k)}">${esc(k)}: <code>${esc(x.length > 60 ? x.slice(0, 60) + '…' : x)}</code></span>`).join('')}
      ${parsed}
      <span class="sp">${doc ? `<a class="btn" href="/doc/${doc.slug}">Rendered</a>` : ''}${ghFile(path) ? `<a class="btn" href="${esc(ghFile(path))}" target="_blank" rel="noopener">${GH} GitHub</a>` : `<span class="pill" title="Not committed to GitHub yet">local only</span>`}<button class="btn" id="wrapbtn">Wrap</button><button class="btn" id="copybtn">Copy</button><a class="btn" href="/raw/${esc(path)}" target="_blank" download>Download</a></span></div></div>
      <div class="vbody" id="vb"><div class="loading">Loading…</div></div>`;
    const vb = $('#vb');
    if (['png', 'jpg', 'jpeg', 'gif', 'svg', 'webp'].includes(ext)) { vb.innerHTML = `<div class="wrapin"><img src="/raw/${esc(path)}" alt="${esc(path)}"></div>`; return; }
    const tok = ++viewTok;
    const res = await fetch('/raw/' + path); let text = await res.text();
    if (tok !== viewTok) return; // navigated away while loading
    if (ext === 'json') { try { text = JSON.stringify(JSON.parse(text), null, 2); } catch (e) { /* jsonl or invalid */ } }
    const lang = { html: 'xml', js: 'javascript', css: 'css', toml: 'ini', py: 'python', sh: 'bash', json: 'json', c: 'c', ini: 'ini', md: 'markdown', jinja: 'django', yaml: 'yaml', yml: 'yaml', toml: 'ini' }[ext];
    let wrapped = store.get('wrap') === '1';
    if (lang && window.hljs && text.length < 400000) {
      const hl = hljs.highlight(text, { language: lang, ignoreIllegals: true }).value;
      vb.innerHTML = `<pre class="code ${wrapped ? 'wrap' : ''} hljs" style="background:transparent">${splitHl(hl)}</pre>`;
    } else {
      vb.innerHTML = `<pre class="code ${wrapped ? 'wrap' : ''}">${lines(text)}</pre>`;
    }
    $('#wrapbtn').onclick = () => { wrapped = !wrapped; store.set('wrap', wrapped ? '1' : '0'); $('.code', vb).classList.toggle('wrap', wrapped); };
    $('#copybtn').onclick = async () => { try { await navigator.clipboard.writeText(text); $('#copybtn').textContent = 'Copied'; setTimeout(() => { const b = $('#copybtn'); if (b) b.textContent = 'Copy'; }, 1200); } catch (e) { /* no clipboard */ } };
  }
  function lines(t) { return t.replace(/\n$/, '').split('\n').map(l => `<span class="ln">${esc(l) || ' '}</span>`).join(''); }
  // split highlighted html into lines, re-opening spans that cross line breaks
  function splitHl(html) {
    const out = []; let open = []; let line = '';
    const re = /(<span[^>]*>)|(<\/span>)|(\n)|([^<\n]+|<)/g; let m;
    while ((m = re.exec(html))) {
      if (m[1]) { open.push(m[1]); line += m[1]; }
      else if (m[2]) { open.pop(); line += m[2]; }
      else if (m[3]) { out.push(line + '</span>'.repeat(open.length)); line = open.join(''); }
      else line += m[4];
    }
    out.push(line + '</span>'.repeat(open.length));
    return out.map(l => `<span class="ln">${l || ' '}</span>`).join('');
  }
  function parsedFor(path) {
    const c = D.m.code.find(r => r.path === path), k = D.m.kld.find(r => r.path === path), t = D.m.throughput.find(r => r.path === path), u = D.m.cdn.find(r => r.path === path), tl = D.m.tools.find(r => r.path === path);
    const p = [];
    if (c) p.push(`<span class="pill ok">score ${c.pass}/${c.total} · ${c.clean}/${c.ntasks} clean</span>`);
    if (k) p.push(`<span class="pill ok">mean KLD ${k.kld.toFixed(5)} · same top ${k.same_top}%</span>`);
    if (t) p.push(`<span class="pill ok">tg ${fmt(t.tg, 1)} tok/s${t.pp ? ` · pp ${fmt(t.pp, 0)}` : ''}${t.draft ? ` · draft ${t.draft}%` : ''}</span>`);
    if (u) p.push(`<span class="pill ok">${u.ok}/${u.total} URLs resolve</span>`);
    if (tl) p.push(`<span class="pill ${tl.ok ? 'ok' : 'bad'}">tool calls ${tl.ok ? 'correct' : 'wrong'}</span>`);
    return p.join('');
  }

  // ------------------------------------------------------------------ search
  const pal = $('#palette'), qi = $('#q'), res = $('#results');
  let hits = [], sel = 0;
  async function openSearch() {
    pal.hidden = false; qi.focus(); qi.select();
    if (!searchIdx) {
      res.innerHTML = '<div class="empty">Loading index…</div>';
      const secs = await (await fetch('/search.json')).json();
      searchIdx = [
        ...D.docs.map(d => ({ k: 'doc', t: d.title, p: d.path, x: '', h: `/doc/${d.slug}`, l: d.title.toLowerCase() + ' ' + d.path.toLowerCase() })),
        ...secs.filter(s => s.i).map(s => { const d = docBySlug(s.d); return { k: 'section', t: s.t, p: `${projById(d.project)?.name} · ${d.title}`, x: s.x, h: `/doc/${s.d}/${s.i}`, l: (s.t + ' ' + s.x).toLowerCase(), tl: s.t.toLowerCase() }; }),
        ...models().map(m => ({ k: 'model', t: m.model, p: m.family, x: [m.tput && `gen ${fmt(m.tput.tg, 1)} tok/s`, m.kldv && `KLD ${m.kldv.kld.toFixed(4)}`, m.base && `code ${m.base.pass}/50`].filter(Boolean).join(' · '), h: `/model/${m.model}`, l: m.model.toLowerCase() + ' ' + m.family.toLowerCase() })),
        ...D.files.map(f => ({ k: 'file', t: f.p.split('/').pop(), p: f.p, x: f.h?.model || '', h: fileHref(f.p), l: f.p.toLowerCase() + ' ' + (f.h?.model || '').toLowerCase() })),
      ];
    }
    doSearch();
  }
  function closeSearch() { pal.hidden = true; }
  function doSearch() {
    if (!searchIdx) return;
    const q = qi.value.trim().toLowerCase();
    const toks = q.split(/\s+/).filter(Boolean);
    if (!toks.length) {
      hits = D.docs.map(d => ({ k: 'doc', t: d.title, p: d.path, x: '', h: `/doc/${d.slug}` }));
    } else {
      const w = { doc: 30, model: 25, section: 10, file: 4 };
      hits = [];
      for (const it of searchIdx) {
        let s = 0, ok = true;
        for (const t of toks) {
          const i = it.l.indexOf(t); if (i < 0) { ok = false; break; }
          s += (it.tl || it.t.toLowerCase()).includes(t) ? 20 : 1;
          if (it.k === 'section') { let c = 0, j = i; while (j >= 0 && c < 8) { c++; j = it.l.indexOf(t, j + t.length); } s += c; }
        }
        if (ok) hits.push({ ...it, s: s + w[it.k] });
      }
      hits.sort((a, b) => b.s - a.s); hits = hits.slice(0, 60);
    }
    sel = 0; renderHits(toks);
  }
  function snippet(x, toks) {
    if (!x) return '';
    const l = x.toLowerCase(); let i = -1;
    for (const t of toks) { i = l.indexOf(t); if (i >= 0) break; }
    const s = Math.max(0, i - 70), part = (s ? '…' : '') + x.slice(s, s + 220);
    let h = esc(part);
    for (const t of toks) if (t.length > 1) h = h.replace(new RegExp(esc(t).replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'gi'), m => `<mark>${m}</mark>`);
    return h;
  }
  function renderHits(toks) {
    res.innerHTML = hits.length ? hits.map((h, i) => `<a class="res ${i === sel ? 'on' : ''}" href="${esc(h.h)}" data-i="${i}"><div class="rt">${esc(h.t)} <span class="pill">${h.k}</span></div><div class="rp">${esc(h.p)}</div>${h.x ? `<div class="rs">${snippet(h.x, toks)}</div>` : ''}</a>`).join('') : '<div class="empty">No matches.</div>';
  }
  function moveSel(d) {
    sel = Math.max(0, Math.min(hits.length - 1, sel + d));
    $$('.res', res).forEach((a, i) => a.classList.toggle('on', i === sel));
    $('.res.on', res)?.scrollIntoView({ block: 'nearest' });
  }
  qi.addEventListener('input', doSearch);
  qi.addEventListener('keydown', e => {
    if (e.key === 'ArrowDown') { e.preventDefault(); moveSel(1); }
    else if (e.key === 'ArrowUp') { e.preventDefault(); moveSel(-1); }
    else if (e.key === 'Enter' && hits[sel]) { e.preventDefault(); go(hits[sel].h); closeSearch(); }
    else if (e.key === 'Escape') closeSearch();
  });
  res.addEventListener('click', e => { if (e.target.closest('.res')) closeSearch(); });
  pal.addEventListener('mousedown', e => { if (e.target === pal) closeSearch(); });
  $('#searchbtn').onclick = openSearch;
  addEventListener('keydown', e => {
    const typing = /INPUT|TEXTAREA|SELECT/.test(document.activeElement?.tagName);
    if ((e.key === 'k' && (e.metaKey || e.ctrlKey)) || (e.key === '/' && !typing)) { e.preventDefault(); openSearch(); }
    else if (e.key === 'Escape' && !pal.hidden) closeSearch();
  });

  // ------------------------------------------------------------------ chrome
  $('#navtoggle').onclick = () => $('#mainnav').classList.toggle('open');
  // the narrow-screen drawer closes on a tap outside it
  document.addEventListener('click', e => {
    if ($('#mainnav').classList.contains('open') && !e.target.closest('#mainnav, #navtoggle')) $('#mainnav').classList.remove('open');
  });
  $('#themebtn').onclick = () => {
    const cur = document.documentElement.dataset.theme || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
    const next = cur === 'dark' ? 'light' : 'dark';
    document.documentElement.dataset.theme = next; store.set('theme', next); syncHl();
  };
  function syncHl() {
    const t = document.documentElement.dataset.theme;
    $('#hl-light').media = t ? (t === 'light' ? 'all' : 'not all') : '(prefers-color-scheme: light)';
    $('#hl-dark').media = t ? (t === 'dark' ? 'all' : 'not all') : '(prefers-color-scheme: dark)';
  }
  syncHl();

  // links from before path routing (/#/doc/x) still resolve
  if (location.hash.startsWith('#/')) history.replaceState(null, '', location.hash.slice(1));
  fetch('/data.json').then(r => r.json()).then(d => { D = d; addEventListener('popstate', route); route(); })
    .catch(e => { app.innerHTML = `<div class="wrap"><div class="note">Couldn't load data.json: ${esc(e.message)}</div></div>`; });
})();
