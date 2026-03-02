/* Shared dashboard utilities — included by every page */

/* ========== Fullscreen toggle ========== */
function toggleFullscreen() {
  if (!document.fullscreenElement) document.documentElement.requestFullscreen().catch(()=>{});
  else document.exitFullscreen();
}

/* ========== Help modal ========== */
function showHelp() {
  let m = document.getElementById('help-modal');
  if (m) { m.style.display = m.style.display === 'flex' ? 'none' : 'flex'; return; }
  m = document.createElement('div');
  m.id = 'help-modal';
  m.style.cssText = 'position:fixed;inset:0;background:rgba(0,0,0,0.5);display:flex;align-items:center;justify-content:center;z-index:9999';
  m.innerHTML = `<div style="background:#fff;border-radius:12px;padding:32px;max-width:500px;width:90%;max-height:80vh;overflow-y:auto;box-shadow:0 8px 32px rgba(0,0,0,.2)">
    <h2 style="margin:0 0 16px;font-size:1.3em">Keyboard Shortcuts</h2>
    <table style="width:100%;border-collapse:collapse;font-size:0.95em">
      <tr><td style="padding:6px 0"><kbd style="background:#f5f5f5;padding:2px 8px;border-radius:4px;border:1px solid #ddd">1-9</kbd></td><td>Navigate pages</td></tr>
      <tr><td style="padding:6px 0"><kbd style="background:#f5f5f5;padding:2px 8px;border-radius:4px;border:1px solid #ddd">F</kbd></td><td>Toggle fullscreen</td></tr>
      <tr><td style="padding:6px 0"><kbd style="background:#f5f5f5;padding:2px 8px;border-radius:4px;border:1px solid #ddd">R</kbd></td><td>Refresh data</td></tr>
      <tr><td style="padding:6px 0"><kbd style="background:#f5f5f5;padding:2px 8px;border-radius:4px;border:1px solid #ddd">P</kbd></td><td>Print / Export PDF</td></tr>
      <tr><td style="padding:6px 0"><kbd style="background:#f5f5f5;padding:2px 8px;border-radius:4px;border:1px solid #ddd">?</kbd></td><td>This help</td></tr>
      <tr><td style="padding:6px 0"><kbd style="background:#f5f5f5;padding:2px 8px;border-radius:4px;border:1px solid #ddd">Esc</kbd></td><td>Close modal</td></tr>
    </table>
    <button onclick="this.closest('#help-modal').style.display='none'" style="margin-top:20px;padding:8px 24px;border:none;background:#2196f3;color:#fff;border-radius:6px;cursor:pointer;font-size:0.95em">Close</button>
  </div>`;
  m.addEventListener('click', e => { if (e.target === m) m.style.display = 'none'; });
  document.body.appendChild(m);
}

/* ========== Loading overlay ========== */
function showLoading() {
  let l = document.getElementById('loading-overlay');
  if (!l) {
    l = document.createElement('div');
    l.id = 'loading-overlay';
    l.style.cssText = 'position:fixed;inset:0;background:rgba(255,255,255,0.7);display:flex;align-items:center;justify-content:center;z-index:9998;transition:opacity 0.2s';
    l.innerHTML = '<div style="background:#fff;padding:16px 32px;border-radius:8px;box-shadow:0 4px 16px rgba(0,0,0,.1);display:flex;align-items:center;gap:12px"><div style="width:20px;height:20px;border:3px solid #e0e0e0;border-top-color:#2196f3;border-radius:50%;animation:spin 0.8s linear infinite"></div><span>Loading...</span></div>';
    const style = document.createElement('style');
    style.textContent = '@keyframes spin{to{transform:rotate(360deg)}}';
    document.head.appendChild(style);
    document.body.appendChild(l);
  }
  l.style.display = 'flex';
  l.style.opacity = '1';
}
function hideLoading() {
  const l = document.getElementById('loading-overlay');
  if (l) { l.style.opacity = '0'; setTimeout(() => l.style.display = 'none', 200); }
}

/* ========== Data quality footer ========== */
function renderDataFooter() {
  const footer = document.querySelector('.data-footer');
  if (!footer) return;
  const c = DASHBOARD_DATA.counts;
  if (!c) return;
  const total = (c.deals||0) + (c.calls||0) + (c.emails||0) + (c.meetings||0) + (c.notes||0) + (c.line_items||0);
  const filled = ['deals','calls','emails','meetings','notes','line_items'].filter(k => (c[k]||0) > 0).length;
  const pct = Math.round(filled / 6 * 100);
  const gen = (DASHBOARD_DATA.meta.generated_at || '').slice(0,16).replace('T',' ');
  footer.innerHTML = `
    <div style="display:flex;justify-content:center;gap:24px;flex-wrap:wrap;align-items:center">
      <span>Data: ${gen} UTC</span>
      <span>|</span>
      <span>Records: ${total.toLocaleString()}</span>
      <span>|</span>
      <span>Data Sources: <strong>${pct}%</strong> (${filled}/6 active)</span>
      <span>|</span>
      <span>Source: HubSpot CRM API</span>
      <span>|</span>
      <span style="opacity:0.7">Press <kbd style="background:#f5f5f5;padding:1px 5px;border-radius:3px;border:1px solid #ddd;font-size:0.85em">?</kbd> for shortcuts</span>
    </div>`;
}

/* ========== Keyboard handler ========== */
document.addEventListener('keydown', function(e) {
  if (e.target.tagName === 'INPUT' || e.target.tagName === 'SELECT' || e.target.tagName === 'TEXTAREA') return;
  if (e.key === 'f' || e.key === 'F') { toggleFullscreen(); e.preventDefault(); return; }
  if (e.key === '?' || (e.key === '/' && e.shiftKey)) { showHelp(); e.preventDefault(); return; }
  if (e.key === 'Escape') {
    const hm = document.getElementById('help-modal');
    if (hm) hm.style.display = 'none';
    return;
  }
});

/* ========== Compare dropdown ========== */
function injectCompareDropdown() {
  const navPeriod = document.querySelector('.nav-period');
  if (!navPeriod || document.getElementById('compare-select')) return;
  const sel = document.createElement('select');
  sel.id = 'compare-select';
  sel.style.cssText = 'padding:4px 8px;border:1px solid var(--color-border,#dee2e6);border-radius:4px;font-size:var(--font-size-sm,0.8rem);margin-left:8px';
  sel.innerHTML = '<option value="">Compare vs\u2026</option><option value="all">vs All Data</option><option value="3m">vs 3 Months</option><option value="1m">vs This Month</option><option value="1w">vs This Week</option>';
  sel.onchange = function() {
    window._comparePeriod = this.value || null;
    if (typeof renderPage === 'function') renderPage();
    renderCompareOverlay();
  };
  navPeriod.appendChild(sel);
}

/* KPI label -> data path mapping for compare overlay */
const _kpiMap = {
  'revenue':          d => d.revenue.total,
  'total revenue':    d => d.revenue.total,
  'won deals':        d => d.revenue.won_count,
  'deals won':        d => d.revenue.won_count,
  'lost deals':       d => d.revenue.lost_count,
  'deals lost':       d => d.revenue.lost_count,
  'pipeline value':   d => d.pipeline_value,
  'pipeline':         d => d.pipeline_value,
  'weighted pipeline':d => d.weighted_pipeline || 0,
  'calls':            d => d.calls.total,
  'total calls':      d => d.calls.total,
  'emails sent':      d => d.emails.sent,
  'emails':           d => d.emails.sent,
  'meetings':         d => d.meetings.total,
  'avg deal size':    d => d.avg_deal_size || 0,
  'avg days to close':d => d.avg_days_to_close || 0,
  'win rate':         d => {const t=d.revenue.won_count+d.revenue.lost_count;return t>0?d.revenue.won_count/t*100:0;},
  'connect rate':     d => d.calls.connect_rate || 0,
  'activity per deal':d => d.activity_per_deal || 0,
  'open deals':       d => d.pipeline_open_deals || 0,
  'stale deals':      d => d.stale_deals_count || 0,
};

function renderCompareOverlay() {
  document.querySelectorAll('.kpi-compare-badge').forEach(el => el.remove());

  const cp = window._comparePeriod;
  if (!cp || !DASHBOARD_DATA.periods[cp]) return;
  const currentKey = (typeof currentPeriod !== 'undefined') ? currentPeriod : 'all';
  if (cp === currentKey) return;

  const compareData = DASHBOARD_DATA.periods[cp];

  document.querySelectorAll('.kpi-card').forEach(card => {
    const label = card.querySelector('.kpi-label');
    if (!label) return;
    const text = label.textContent.toLowerCase().trim();

    let getter = null;
    for (const [key, fn] of Object.entries(_kpiMap)) {
      if (text.includes(key)) { getter = fn; break; }
    }
    if (!getter) return;

    let cmpVal;
    try { cmpVal = getter(compareData); } catch(e) { return; }
    if (cmpVal == null || isNaN(cmpVal)) return;

    const valEl = card.querySelector('.kpi-value');
    if (!valEl) return;
    const curText = valEl.textContent.replace(/[^\d.,-]/g, '').replace(/\./g, '').replace(',', '.');
    const curVal = parseFloat(curText);
    if (isNaN(curVal) || curVal === 0 && cmpVal === 0) return;

    const delta = cmpVal !== 0 ? ((curVal - cmpVal) / Math.abs(cmpVal) * 100) : (curVal > 0 ? 100 : 0);
    const isUp = delta > 2;
    const isDown = delta < -2;
    const arrow = isUp ? '\u2191' : isDown ? '\u2193' : '\u2192';
    const color = isUp ? '#4caf50' : isDown ? '#f44336' : '#9e9e9e';
    const badge = document.createElement('span');
    badge.className = 'kpi-compare-badge';
    badge.style.cssText = `display:inline-block;font-size:0.65em;font-weight:600;padding:2px 6px;border-radius:4px;margin-left:6px;background:${color}15;color:${color};vertical-align:middle`;
    badge.textContent = `${arrow} ${Math.abs(delta).toFixed(1)}%`;
    badge.title = `vs ${cp}: ${typeof cmpVal === 'number' && cmpVal > 100 ? cmpVal.toLocaleString('de-DE') : cmpVal}`;
    valEl.appendChild(badge);
  });
}

/* ========== IN-CAD Logo ========== */
function injectLogo() {
  const brand = document.querySelector('.nav-brand');
  if (!brand) return;
  brand.innerHTML = '<svg width="24" height="24" viewBox="0 0 24 24" fill="none" style="vertical-align:middle;margin-right:6px"><rect width="24" height="24" rx="4" fill="#2196f3"/><path d="M6 7h2v10H6zM10 7h2l4 6v-6h2v10h-2l-4-6v6h-2z" fill="#fff"/></svg> IN-CAD Sales';
}

/* ========== Mobile hamburger menu ========== */
function injectMobileMenu() {
  if (window.innerWidth > 767) return;
  const nav = document.querySelector('.nav');
  if (!nav || document.querySelector('.mobile-menu-btn')) return;
  const btn = document.createElement('button');
  btn.className = 'mobile-menu-btn';
  btn.innerHTML = '\u2630';
  btn.setAttribute('aria-label', 'Menu');
  btn.onclick = function() {
    const links = document.querySelector('.nav-links');
    if (links) links.classList.toggle('mobile-open');
  };
  nav.insertBefore(btn, nav.firstChild);
}

/* ========== KPI card drill-down ========== */
function setupKPIDrillDown() {
  document.addEventListener('click', function(e) {
    const card = e.target.closest('.kpi-card');
    if (!card) return;
    const label = card.querySelector('.kpi-label');
    if (!label) return;
    const text = label.textContent.toLowerCase();
    if (text.includes('pipeline')) window.location.href = 'pipeline.html';
    else if (text.includes('call') || text.includes('telemarket')) window.location.href = 'team.html';
    else if (text.includes('deal') || text.includes('won')) window.location.href = 'analytics.html';
    else if (text.includes('email')) window.location.href = 'marketing.html';
    else if (text.includes('product')) window.location.href = 'products.html';
  });
}

/* ========== Auto-format chart labels (week/month → human readable) ========== */
function autoFormatChartLabels(cfg) {
  if (cfg && cfg.data && Array.isArray(cfg.data.labels)) {
    cfg.data.labels = cfg.data.labels.map(l => {
      if (typeof l !== 'string') return l;
      if (/^\d{4}-W\d{1,2}$/.test(l)) return weekToDateRange(l);
      if (/^\d{4}-\d{2}$/.test(l)) return monthToLabel(l);
      return l;
    });
  }
  return cfg;
}

/* ========== Auto-hook renderPage for compare overlay + date banner ========== */
let _renderPagePatched = false;
function patchRenderPage() {
  if (_renderPagePatched || typeof renderPage !== 'function') return;
  const _orig = renderPage;
  window.renderPage = function() {
    _orig.apply(this, arguments);
    setTimeout(renderCompareOverlay, 10);
    updateDateRangeBanner();
  };
  _renderPagePatched = true;
}

/* ========== Week label formatter ========== */
function weekToDateRange(weekStr) {
  const m = weekStr.match(/^(\d{4})-W(\d{1,2})$/);
  if (!m) return weekStr;
  const year = parseInt(m[1]);
  const weekNum = parseInt(m[2]);
  const jan1 = new Date(year, 0, 1);
  const dayOfWeek = jan1.getDay();
  const firstMonday = new Date(year, 0, 1 + ((8 - dayOfWeek) % 7));
  const weekStart = new Date(firstMonday);
  weekStart.setDate(firstMonday.getDate() + (weekNum - 1) * 7);
  const weekEnd = new Date(weekStart);
  weekEnd.setDate(weekStart.getDate() + 6);
  const fmtShort = (d) => d.toLocaleDateString('en-GB', { day: '2-digit', month: 'short' });
  return `${fmtShort(weekStart)}–${fmtShort(weekEnd)}`;
}

function monthToLabel(monthStr) {
  const m = monthStr.match(/^(\d{4})-(\d{2})$/);
  if (!m) return monthStr;
  const d = new Date(parseInt(m[1]), parseInt(m[2]) - 1, 1);
  return d.toLocaleDateString('en-GB', { month: 'short', year: 'numeric' });
}

/* ========== Period date labels ========== */
function updatePeriodLabels() {
  const sel = document.getElementById('period-select');
  if (!sel) return;
  const periods = DASHBOARD_DATA.periods;
  const fmtDate = (s) => {
    if (!s) return '';
    const d = new Date(s + 'T00:00:00');
    return d.toLocaleDateString('en-GB', { day: '2-digit', month: 'short' });
  };
  const fmtDateY = (s) => {
    if (!s) return '';
    const d = new Date(s + 'T00:00:00');
    return d.toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' });
  };

  const labels = {
    'all': p => `All Data (${fmtDateY(p.start)} – ${fmtDate(p.end)})`,
    '3m': p => `Last 3 Mo (${fmtDateY(p.start)} – ${fmtDate(p.end)})`,
    '1m': p => `This Month (${fmtDate(p.start)} – ${fmtDate(p.end)})`,
    '1w': p => `This Week (${fmtDate(p.start)} – ${fmtDate(p.end)})`,
  };

  Array.from(sel.options).forEach(opt => {
    const pk = opt.value;
    const p = periods[pk];
    if (p && labels[pk]) {
      opt.textContent = p.label || labels[pk](p);
    }
  });

  updateDateRangeBanner();
}

function updateDateRangeBanner() {
  let banner = document.getElementById('date-range-banner');
  const periods = DASHBOARD_DATA.periods;
  const pk = (typeof currentPeriod !== 'undefined') ? currentPeriod : '9m';
  const p = periods[pk];
  if (!p) return;

  const fmtFull = (s) => {
    if (!s) return '';
    const d = new Date(s + 'T00:00:00');
    return d.toLocaleDateString('en-GB', { weekday: 'short', day: '2-digit', month: 'short', year: 'numeric' });
  };

  const text = `${fmtFull(p.start)}  →  ${fmtFull(p.end || new Date().toISOString().slice(0,10))}`;

  if (!banner) {
    banner = document.createElement('div');
    banner.id = 'date-range-banner';
    banner.style.cssText = 'text-align:center;padding:4px 12px;font-size:0.78rem;color:#6c757d;background:#f8f9fa;border-bottom:1px solid #e9ecef;font-weight:500;letter-spacing:0.3px';
    const nav = document.querySelector('.nav');
    if (nav && nav.parentNode) {
      nav.parentNode.insertBefore(banner, nav.nextSibling);
    }
  }
  banner.textContent = text;
}

/* ========== Init ========== */
document.addEventListener('DOMContentLoaded', () => {
  renderDataFooter();
  injectLogo();
  injectCompareDropdown();
  injectMobileMenu();
  setupKPIDrillDown();
  patchRenderPage();
  updatePeriodLabels();
});

window.addEventListener('resize', () => {
  if (window.innerWidth <= 767 && !document.querySelector('.mobile-menu-btn')) injectMobileMenu();
});
