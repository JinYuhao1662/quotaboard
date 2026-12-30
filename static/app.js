/* Coding Plan 额度看板 · 前端（原生 JS，无依赖）。数据通过 /api/accounts 读写。 */
'use strict';

/* ===================== 图标 ===================== */
const ICONS = {
  copy: '<rect x="9" y="9" width="13" height="13" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>',
  eye: '<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
  eyeoff: '<path d="M17.94 17.94A10.07 10.07 0 0 1 12 20c-7 0-11-8-11-8a18.45 18.45 0 0 1 5.06-5.94M9.9 4.24A9.12 9.12 0 0 1 12 4c7 0 11 8 11 8a18.5 18.5 0 0 1-2.16 3.19m-6.72-1.07a3 3 0 1 1-4.24-4.24"/><line x1="1" y1="1" x2="23" y2="23"/>',
  refresh: '<path d="M21 12a9 9 0 1 1-3-6.7"/><polyline points="21 3 21 9 15 9"/>',
  mail: '<rect x="2" y="4" width="20" height="16" rx="2"/><path d="m2 7 10 7 10-7"/>',
  at: '<circle cx="12" cy="12" r="4"/><path d="M16 8v5a3 3 0 0 0 6 0v-1a10 10 0 1 0-3.92 7.94"/>',
  phone: '<rect x="7" y="2" width="10" height="20" rx="2"/><line x1="11" y1="18" x2="13" y2="18"/>',
  message: '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
  shield: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
  key: '<circle cx="7.5" cy="15.5" r="5.5"/><path d="m21 2-9.6 9.6"/><path d="m15.5 7.5 3 3L22 7l-3-3"/>',
  edit: '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4Z"/>',
  check: '<polyline points="20 6 9 17 4 12"/>',
  checkcircle: '<path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/>',
  alert: '<path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/>',
  xcircle: '<circle cx="12" cy="12" r="10"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/>',
  ban: '<circle cx="12" cy="12" r="10"/><line x1="4.93" y1="4.93" x2="19.07" y2="19.07"/>',
  info: '<circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/>',
  star: '<polygon points="12 2 15.09 8.26 22 9.27 17 14.14 18.18 21.02 12 17.77 5.82 21.02 7 14.14 2 9.27 8.91 8.26 12 2"/>',
  gauge: '<path d="m12 14 4-4"/><path d="M3.34 19a10 10 0 1 1 17.32 0"/>',
  calendar: '<rect x="3" y="4" width="18" height="18" rx="2"/><line x1="16" y1="2" x2="16" y2="6"/><line x1="8" y1="2" x2="8" y2="6"/><line x1="3" y1="10" x2="21" y2="10"/>',
  user: '<path d="M20 21v-2a4 4 0 0 0-4-4H8a4 4 0 0 0-4 4v2"/><circle cx="12" cy="7" r="4"/>',
  users: '<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
  note: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41"/>',
  moon: '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>',
  target: '<circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="3"/>',
  plus: '<line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/>',
  minus: '<line x1="5" y1="12" x2="19" y2="12"/>',
  archive: '<polyline points="21 8 21 21 3 21 3 8"/><rect x="1" y="3" width="22" height="5"/><line x1="10" y1="12" x2="14" y2="12"/>',
  restore: '<polyline points="9 14 4 9 9 4"/><path d="M20 20v-7a4 4 0 0 0-4-4H4"/>',
  lock: '<rect x="3" y="11" width="18" height="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>',
  chevron: '<polyline points="9 18 15 12 9 6"/>',
};
const icon = (n, cls = '') => `<svg class="i ${cls}" viewBox="0 0 24 24" aria-hidden="true">${ICONS[n]}</svg>`;
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

/* ===================== 常量 ===================== */
const DAYS = ['周一', '周二', '周三', '周四', '周五', '周六', '周日'];
const LOW_USED = 80;      // 已用 ≥ 80% 视为「紧张」
const SOON_DAYS = 5;      // 5 天内到期视为「即将到期」
const STATUS = {
  ok:        { label: '可用',   icon: 'checkcircle' },
  low:       { label: '紧张',   icon: 'alert' },
  exhausted: { label: '耗尽',   icon: 'xcircle' },
  reset:     { label: '已重置', icon: 'refresh' },
  expired:   { label: '已到期', icon: 'ban' },
  stale:     { label: '待刷新', icon: 'refresh' },
};
const ARCHIVE_REASONS = {
  banned:  { label: '已封号', icon: 'lock' },
  expired: { label: '已到期', icon: 'ban' },
  other:   { label: '其他',   icon: 'archive' },
};
// 服务商和档位平铺在一个字段里：Claude 5X、Claude 20X、ChatGPT 5X…… 下面是新增账号时的候选，也可以手填别的
const PROVIDER_BASES = ['Claude', 'ChatGPT', 'Gemini', 'Copilot', 'Cursor'];
const TIERS = ['5X', '20X'];
const DEFAULT_TIER = '20X';                              // 升级前的账号都按 20X 处理（后端迁移时已改名）
const PROVIDER_PRESETS = PROVIDER_BASES.flatMap(b => TIERS.map(t => `${b} ${t}`));
const TIER_RE = /^(.*?)[\s_-]*(\d+)\s*[x×]$/i;
function provParts(p) {                                  // 'Claude 20X' → { base: 'claude', tier: 20 }；没写档位的 tier 为 0
  const s = String(p || '').trim();
  const m = TIER_RE.exec(s);
  return m && m[1] ? { base: m[1].toLowerCase(), tier: +m[2] } : { base: s.toLowerCase(), tier: 0 };
}
// 服务商色卡：常见名字固定配色；数据里出现的其它服务商按名称顺序从备用色卡里领一个（同一份数据里稳定）。同名不同档位同色
const PROVIDER_COLORS = { claude: '#e8743b', anthropic: '#e8743b', chatgpt: '#6d5ce7', gpt: '#6d5ce7', openai: '#6d5ce7', codex: '#6d5ce7', gemini: '#d9538f', google: '#d9538f', copilot: '#4b8ad6', cursor: '#b8860b', kimi: '#1f9bcf', deepseek: '#4f6bed', qwen: '#7c3aed', windsurf: '#0ea5a4', trae: '#c2410c' };
const PROVIDER_FALLBACK = ['#0f766e', '#a21caf', '#b45309', '#1d4ed8', '#be123c', '#4d7c0f', '#6b7280'];
// 时间线里服务商的排列顺序：Claude 最上，ChatGPT 其次……不在表里的按名称排在最后；同名的 5X 在 20X 前面
const PROVIDER_RANK = { claude: 0, anthropic: 0, chatgpt: 1, gpt: 1, openai: 1, codex: 1, gemini: 2, google: 2, copilot: 3, cursor: 4, kimi: 5, deepseek: 6, qwen: 7, windsurf: 8, trae: 9 };
const baseRank = k => (k in PROVIDER_RANK ? PROVIDER_RANK[k] : 99);
function cmpProvider(pa, pb) {
  const a = provParts(pa), b = provParts(pb);
  return baseRank(a.base) - baseRank(b.base) || a.base.localeCompare(b.base, 'zh-Hans-CN') || a.tier - b.tier
    || String(pa || '').localeCompare(String(pb || ''), 'zh-Hans-CN');
}
let providerOrder = [];
function refreshProviderOrder() {
  providerOrder = [...new Set(accounts.map(a => provParts(a.provider).base).filter(k => k && !PROVIDER_COLORS[k]))].sort();
}
function provColor(p) {
  const k = provParts(p).base;
  if (PROVIDER_COLORS[k]) return PROVIDER_COLORS[k];
  const i = providerOrder.indexOf(k);
  return i < 0 ? '#8a9a94' : PROVIDER_FALLBACK[i % PROVIDER_FALLBACK.length];
}
const ownerLabel = a => a.owners.join('、') || '仅管理员';
const H = 3600e3, D = 24 * H;
const pad = n => String(n).padStart(2, '0');
const dateStr = d => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const nowLocalStr = () => { const d = new Date(); return `${dateStr(d)}T${pad(d.getHours())}:${pad(d.getMinutes())}`; };   // datetime-local 控件的值格式
const fmtFull = d => `${dateStr(d)} ${pad(d.getHours())}:${pad(d.getMinutes())}`;                                          // 带年份：归档的账号可能放很久
const toLocalInput = s => (s.includes('T') ? s.slice(0, 16) : s + 'T00:00');                                              // 旧数据只有日期时补 00:00
const parseLocal = s => new Date(s.includes('T') ? s : s + 'T00:00');                                                       // 不带时区 → 按本地时间解析

/* ===================== 状态 ===================== */
let accounts = [];
let session = null;
let refreshing = null;
let loadVersion = 0;
let view = 'cards';
let sortBy = 'provider';
let filterProvider = '';
let filterOwner = '';
let archiveOpen = false;                                 // 归档栏默认收起
const revealed = new Set();
// 记住排序 / 视图 / 筛选 / 归档栏是否展开（仅本浏览器）
const prefsKey = () => `quotaboard.prefs.${session.username || 'local'}`;
function loadPrefs() {
  try {
    const p = JSON.parse(localStorage.getItem(prefsKey()) || '{}');
    if (['provider', 'reset', 'expiry'].includes(p.sortBy)) sortBy = p.sortBy;
    if (['cards', 'table'].includes(p.view)) view = p.view;
    if (typeof p.filterOwner === 'string') filterOwner = p.filterOwner;
    if (typeof p.filterProvider === 'string') filterProvider = p.filterProvider;
    if (typeof p.archiveOpen === 'boolean') archiveOpen = p.archiveOpen;
  } catch { /* 私密模式等 */ }
  // 网址里的 ?user=名字 / ?provider=名字 优先：每个人可以收藏自己的地址
  const q = new URLSearchParams(location.search);
  if (q.has('user')) filterOwner = q.get('user').trim();
  if (q.has('provider')) filterProvider = q.get('provider').trim();
}
function savePrefs() {
  try { localStorage.setItem(prefsKey(), JSON.stringify({ sortBy, view, filterOwner, filterProvider, archiveOpen })); } catch { /* ignore */ }
  syncUrl();
}
function syncUrl() {   // 地址栏跟着筛选走，随时可以复制 / 收藏
  const q = new URLSearchParams();
  if (filterOwner) q.set('user', filterOwner);
  if (filterProvider) q.set('provider', filterProvider);
  const qs = q.toString();
  const next = location.pathname + (qs ? '?' + qs : '') + location.hash;
  if (next !== location.pathname + location.search + location.hash) history.replaceState(null, '', next);
}

/* ===================== API ===================== */
async function api(method, path, body, { keepalive = false } = {}) {
  const res = await fetch(path, {
    method, keepalive,
    headers: body !== undefined ? { 'Content-Type': 'application/json' } : {},
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });
  if (res.status === 401) {                       // 会话过期 / 未登录：回登录页
    location.href = '/login';
    throw new Error('未登录');
  }
  let data = null;
  try { data = await res.json(); } catch { /* 无 JSON 体 */ }
  if (!res.ok) throw new Error((data && data.error) || `${res.status} ${res.statusText}`);
  return data;
}
async function load() {
  const version = ++loadVersion;
  try {
    const { accounts: list, ...identity } = await api('GET', '/api/accounts');
    if (version !== loadVersion) return;                    // 请求期间已保存新数据
    if (session && (session.username !== identity.username || session.isAdmin !== identity.isAdmin)) {
      location.reload();                                  // 其他标签页切换用户，清空当前页面的表单等旧状态
      return;
    }
    const first = !session;
    session = identity;
    accounts = list;
    syncQuotaDialogs();
    if (first) {
      loadPrefs();
      document.getElementById('sort').value = sortBy;
      applyViewButtons();
    }
    render();
    return true;
  } catch (e) {
    toast(`加载失败：${e.message}`);
  }
}
function replaceLocal(saved) {
  loadVersion++;
  const i = accounts.findIndex(a => a.id === saved.id);
  if (i >= 0) accounts[i] = saved; else accounts.push(saved);
}
async function saveAccount(id, data) {
  const saved = id ? await api('PUT', `/api/accounts/${id}`, data) : await api('POST', '/api/accounts', data);
  replaceLocal(saved);
  render();
  return saved;
}
async function setUsed(id, used) {
  replaceLocal(await api('PUT', `/api/accounts/${id}`, { used }));
  render();
}
async function deleteAccount(id) {
  await api('DELETE', `/api/accounts/${id}`);
  loadVersion++;
  accounts = accounts.filter(a => a.id !== id);
  render();
}
async function setArchived(id, archived, reason) {
  try {
    replaceLocal(await api('PUT', `/api/accounts/${id}`, archived ? { archived: true, archiveReason: reason } : { archived: false }));
    render();
    toast(archived ? '已移到归档栏（页面底部）' : '已移回账号区');
  } catch (err) {
    toast(`${archived ? '归档' : '移回'}失败：${err.message}`);
  }
}

function renderRefreshButtons() {
  const supported = accounts.filter(a => !a.archived && a.quotaConfigured != null);
  document.getElementById('quotaTools').hidden = !supported.length;
  const auto = session.refreshMinutes ? `每 ${session.refreshMinutes} 分钟自动查询` : '自动查询已关闭';
  const ready = supported.filter(a => a.quotaConfigured).length;
  document.getElementById('quotaHint').textContent = `Codex · ${auto} · 已配置 ${ready}/${supported.length}`;
  document.querySelectorAll('[data-refresh]').forEach(btn => {
    const key = btn.dataset.refresh;
    const active = refreshing === key;
    btn.disabled = !!refreshing;
    btn.classList.toggle('loading', active);
    btn.innerHTML = icon('refresh', 'sm') + (active ? '查询中…' : key === 'all' ? '刷新全部余量' : '刷新余量');
  });
}
async function refreshQuota(key) {
  if (refreshing) return;
  refreshing = key;
  renderRefreshButtons();
  try {
    const path = key === 'all' ? '/api/accounts/refresh' : `/api/accounts/${key}/refresh`;
    const { results } = await api('POST', path, {});
    if (!await load()) return;
    const failed = results.filter(r => !r.ok);
    if (!results.length) toast('没有可查询的账号');
    else if (key !== 'all') toast(failed.length ? `刷新失败：${failed[0].error}` : '余量已刷新');
    else if (!failed.length) toast(`已刷新 ${results.length} 个账号的余量`);
    else toast(`成功 ${results.length - failed.length} 个，失败 ${failed.length} 个 · ${failed[0].error}`);
  } catch (e) { toast(`刷新失败：${e.message}`); }
  finally {
    if (refreshing === key) refreshing = null;
    renderRefreshButtons();
  }
}

/* ===================== 派生计算 ===================== */
function nextReset(acc, now = new Date()) {
  const [hh, mm] = String(acc.resetTime || '00:00').split(':').map(Number);
  const d = new Date(now);
  d.setHours(hh || 0, mm || 0, 0, 0);
  const todayIso = ((now.getDay() + 6) % 7) + 1;           // 周一=1 … 周日=7
  d.setDate(d.getDate() + (((acc.resetDay || 1) - todayIso + 7) % 7));
  if (d <= now) d.setDate(d.getDate() + 7);
  return d;
}
function addMonths(date, n) {
  const d = new Date(date); const day = d.getDate();
  d.setMonth(d.getMonth() + n);
  if (d.getDate() !== day) d.setDate(0);                     // 1/31 + 1 月 → 2/28
  return d;
}
function derive(acc, now = new Date()) {
  // 查询到的各窗口独立重置。过了重置时刻保留上次读数，直到下次查询确认。
  const windows = (acc.quotaWindows || []).map(w => {
    const reset = w.resetAt ? new Date(w.resetAt) : null;
    const start = reset && w.seconds > 0 ? new Date(reset.getTime() - w.seconds * 1000) : null;
    return { ...w, reset, start };
  });
  const upcoming = windows.filter(w => w.reset > now).sort((a, b) => a.reset - b.reset);
  const stale = windows.some(w => w.reset && w.reset <= now);
  const next = windows.length ? upcoming[0]?.reset || null : nextReset(acc, now);
  const last = windows.length ? null : new Date(next.getTime() - 7 * D);
  const updated = acc.quotaUpdatedAt ? new Date(acc.quotaUpdatedAt) : null;
  const inferredReset = !!last && !!updated && updated < last;
  const usedEff = inferredReset ? 0 : (acc.used || 0);
  const subStart = acc.subStart ? parseLocal(acc.subStart) : null;
  const subEnd = subStart && !isNaN(subStart) ? addMonths(subStart, 1) : null;
  const daysLeft = subEnd ? Math.ceil((subEnd - now) / D) : null;
  const expired = !!subEnd && subEnd <= now;                 // 到期优先级最高：到期后有额度也不可用
  const expiringSoon = !expired && daysLeft != null && daysLeft <= SOON_DAYS;
  const status = expired ? 'expired' : stale ? 'stale' : inferredReset ? 'reset' : usedEff >= 100 ? 'exhausted' : usedEff >= LOW_USED ? 'low' : 'ok';
  const deadline = expired ? null : (subEnd && (!next || subEnd < next) ? subEnd : next);
  const deadlineType = deadline && deadline === subEnd ? 'expiry' : 'reset';
  return { ...acc, windows, upcoming, next, last, updated, inferredReset, usedEff, subStart, subEnd, daysLeft, expired, expiringSoon, status, deadline, deadlineType };
}
function filtered(archived) {                              // 归档的账号只出现在归档栏，不进总览、时间线和账号区
  let list = accounts.filter(a => !!a.archived === archived).map(a => derive(a));
  if (filterOwner) list = list.filter(a => a.owners.includes(filterOwner));
  if (filterProvider) list = list.filter(a => a.provider === filterProvider);
  return list;
}
function sortedList() {
  const list = filtered(false);
  // 排序只看账号自身属性（服务商、订阅起始、重置时刻、订阅到期），与已用额度无关，拖动进度条不会改变位置
  const bySubStart = (a, b) => String(a.subStart || '').localeCompare(String(b.subStart || '')) || a.id - b.id;   // 起始早的在前，再按录入先后
  const CMP = {
    provider: (a, b) => cmpProvider(a.provider, b.provider) || bySubStart(a, b),
    reset:    (a, b) => (a.next || Infinity) - (b.next || Infinity) || bySubStart(a, b),
    expiry:   (a, b) => (a.subEnd || Infinity) - (b.subEnd || Infinity) || bySubStart(a, b),
  };
  const cmp = CMP[sortBy] || CMP.provider;
  list.sort((a, b) => (a.expired - b.expired) || cmp(a, b));   // 已到期的沉底
  const rec = list.filter(a => a.deadline && a.status !== 'stale' && a.usedEff < 100).sort((a, b) => a.deadline - b.deadline)[0];
  list.forEach(a => { a.recommended = !!rec && a.id === rec.id; });
  return list;
}
const archivedList = () => filtered(true).sort((a, b) => String(b.archivedAt || '').localeCompare(String(a.archivedAt || '')) || b.id - a.id);   // 最近归档的在前

/* ===================== 格式化 ===================== */
function fmtCountdown(ms, short = false) {
  const m = Math.max(0, Math.round(ms / 60000));
  const d = Math.floor(m / 1440), h = Math.floor((m % 1440) / 60), mm = m % 60;
  let s;
  if (d > 0) s = `${d} 天 ${h} 小时`;
  else if (h > 0) s = short ? `${h} 小时` : `${h} 小时 ${mm} 分`;
  else s = `${mm} 分钟`;
  return short ? s : s + '后';
}
function fmtRel(date) {
  const m = Math.round((Date.now() - date) / 60000);
  if (m < 1) return '刚刚';
  if (m < 60) return `${m} 分钟前`;
  const h = Math.floor(m / 60);
  if (h < 24) return `${h} 小时前`;
  return `${Math.floor(h / 24)} 天前`;
}
const fmtWeekTime = d => `${DAYS[(d.getDay() + 6) % 7]} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
const fmtReset = a => a.next ? fmtWeekTime(a.next) : '—';
const fmtDate = d => `${d.getMonth() + 1}/${d.getDate()}`;
const fmtDT = d => `${fmtDate(d)} ${pad(d.getHours())}:${pad(d.getMinutes())}`;

/* ===================== 渲染：总览 ===================== */
function renderOverview(list) {
  const now = Date.now();
  const active = list.filter(a => !a.expired);
  const totalUsed = active.reduce((s, a) => s + a.usedEff, 0);
  const overall = active.length ? Math.round(totalUsed / active.length) : 0;
  const counts = { ok: 0, low: 0, exhausted: 0, reset: 0, expired: 0, stale: 0 };
  list.forEach(a => counts[a.status]++);
  const avail = counts.ok + counts.reset;
  const soonest = active.filter(a => a.next).sort((a, b) => a.next - b.next)[0];
  const expiring = active.filter(a => a.expiringSoon).sort((a, b) => a.subEnd - b.subEnd);
  const rec = list.find(a => a.recommended);
  const ringCls = overall >= 100 ? 's-exhausted' : overall >= LOW_USED ? 's-low' : 's-ok';
  const C = 2 * Math.PI * 52;

  document.getElementById('overview').innerHTML = `
    <div class="card hero">
      <div class="ring ${ringCls}">
        <svg viewBox="0 0 120 120"><circle class="rt" cx="60" cy="60" r="52"/><circle class="rf" cx="60" cy="60" r="52" stroke-dasharray="${C.toFixed(1)}" stroke-dashoffset="${(C * (1 - overall / 100)).toFixed(1)}"/></svg>
        <div class="num"><span>${overall}<small>%</small></span></div>
      </div>
      <div class="body">
        <div class="label">总体已用额度${filterOwner ? ` · ${esc(filterOwner)}` : ''}</div>
        <div class="big">${active.length} 个有效账号<small>折合已用 ${(totalUsed / 100).toFixed(1)} / ${active.length} 份</small></div>
        <div class="segbar">${list.map(a => `<div class="seg s-${a.status}" data-goto="${a.id}" title="${esc(a.name)} · 已用 ${a.usedEff}%${a.expired ? ' · 已到期' : ''}"><i style="width:${a.usedEff}%"></i></div>`).join('')}</div>
        <div class="legend">
          <span><i class="dot s-ok"></i>可用 <b>${counts.ok}</b></span>
          <span><i class="dot s-low"></i>紧张 <b>${counts.low}</b></span>
          <span><i class="dot s-exhausted"></i>耗尽 <b>${counts.exhausted}</b></span>
          <span><i class="dot s-reset"></i>已重置 <b>${counts.reset}</b></span>
          <span><i class="dot s-expired"></i>已到期 <b>${counts.expired}</b></span>
          ${counts.stale ? `<span><i class="dot s-stale"></i>待刷新 <b>${counts.stale}</b></span>` : ''}
        </div>
      </div>
    </div>
    <div class="card tile">
      <div class="label">可用账号</div>
      <div class="value">${avail}<small>/ ${active.length}</small></div>
      <div class="sub">紧张 ${counts.low} · 耗尽 ${counts.exhausted} · 已到期 ${counts.expired}</div>
    </div>
    <div class="card tile">
      <div class="label">最近一次重置</div>
      <div class="value">${soonest ? fmtCountdown(soonest.next - now, true) : '—'}<small>${soonest ? '后' : ''}</small></div>
      <div class="sub">${soonest ? `${esc(soonest.name)} · ${fmtReset(soonest)} · ${STATUS[soonest.status].label}` : '暂无重置时间'}</div>
    </div>
    <div class="card tile">
      <div class="label">即将到期</div>
      <div class="value">${expiring.length ? fmtCountdown(expiring[0].subEnd - now, true) : '—'}<small>${expiring.length ? '后' : ''}</small></div>
      <div class="sub">${expiring.length ? `${esc(expiring[0].name)} ${fmtDT(expiring[0].subEnd)} 到期 · ${SOON_DAYS} 天内共 ${expiring.length} 个` : `${SOON_DAYS} 天内没有订阅到期`}</div>
    </div>
    <div class="card tile">
      <div class="label">建议优先使用</div>
      <div class="value">${rec ? esc(rec.name) : '—'}</div>
      <div class="sub">${rec ? `已用 ${rec.usedEff}% · ${fmtCountdown(rec.deadline - now)}${rec.deadlineType === 'expiry' ? '到期' : '重置'}，先用掉` : '没有可用额度'}</div>
    </div>`;
}

/* ===================== 渲染：泳道时间线（SVG，今天 → 最后一个订阅到期） ===================== */
const TL = { scale: 150, pendingScroll: null, AX: 44, LH: 48, GH: 26, LABEL_W: 212, start: null, W: 0 };   // GH = 服务商分组标题行高
const SCALES = [90, 150, 240];
const dia = (x, y) => `M${x},${y - 6}L${x + 6},${y}L${x},${y + 6}L${x - 6},${y}Z`;

function resetLabel(reset, now) {
  return `${fmtWeekTime(reset)}<tspan class="cd"> · ${fmtCountdown(reset - now)}</tspan>`;
}

// 同一行以最长的有效窗口为底条，短窗口单独标出重置点。查询时刻不参与周期计算。
function quotaLane(a, endT, cy, x, now) {
  const main = a.upcoming.filter(w => w.start && w.start <= now).sort((a, b) => b.seconds - a.seconds)[0];
  let lane = '';
  let textX = 8;
  if (main) {
    const start = Math.max(0, x(main.start));
    const end = x(Math.min(main.reset, endT));
    lane += `<rect class="win cur" x="${start}" y="${cy - 8}" width="${end - start}" height="16" rx="5"><title>${esc(main.label)} · ${fmtDT(main.start)} 至 ${fmtDT(main.reset)}</title></rect>`;
    if (x(main.start) >= 0) lane += `<path class="dia past-dia" d="${dia(start, cy)}"><title>已于 ${fmtDT(main.start)} 重置</title></path>`;
    textX = end - start > 96 ? start + (start ? 14 : 8) : end + 12;
  }
  let labelEnd = 0;
  for (const w of a.upcoming) {
    const reset = w.reset;
    if (reset >= endT) continue;
    const rx = x(reset);
    lane += `<path class="dia" d="${dia(rx, cy)}"><title>${esc(w.label)} · ${fmtDT(reset)} 重置 · 剩余 ${100 - w.used}%</title></path>`;
    const flip = x(endT) - rx < 280 && rx >= 168;
    const left = flip ? rx - 168 : rx + 9;
    if (left >= labelEnd) {
      lane += `<text class="rlabel" x="${flip ? rx - 9 : rx + 9}" y="${cy - 16}" text-anchor="${flip ? 'end' : 'start'}">${resetLabel(reset, now)}</text>`;
      labelEnd = left + 168;
    }
  }
  return lane + `<text class="win-text" x="${textX}" y="${cy + 4}">${a.status === 'stale' ? '上次' : ''}已用 ${a.usedEff}%</text>`;
}

function renderTimeline(list) {
  const host = document.getElementById('timeline');
  const prev = host.querySelector('.tl-scroll');
  const captured = prev ? prev.scrollLeft : null;

  const now = new Date();
  const start = new Date(now); start.setHours(0, 0, 0, 0);
  const active = list.filter(a => !a.expired);
  const lastEnd = active.reduce((m, a) => Math.max(m, a.subEnd ? a.subEnd.getTime() : 0), 0);
  const totalDays = Math.ceil((Math.max(start.getTime() + 8 * D, lastEnd + D) - start.getTime()) / D);
  const W = totalDays * TL.scale;
  // 先按服务商分组（Claude → ChatGPT → …），组内已到期沉底、再按最先到来的到期 / 重置
  const lanes = [...list].sort((a, b) => cmpProvider(a.provider, b.provider) || (a.expired - b.expired) || (a.deadline - b.deadline));
  const rows = [];
  let lastProv = null;
  for (const a of lanes) {
    const p = a.provider || '未填';
    if (p !== lastProv) { rows.push({ type: 'head', provider: p, n: lanes.filter(x => (x.provider || '未填') === p).length }); lastProv = p; }
    rows.push({ type: 'lane', a });
  }
  let yCursor = TL.AX;
  rows.forEach(r => { r.y = yCursor; yCursor += r.type === 'head' ? TL.GH : TL.LH; });
  const Hh = Math.max(yCursor, TL.AX + TL.LH);
  const x = t => (t - start) / D * TL.scale;
  const showHours = TL.scale >= 120;
  TL.start = start; TL.W = W;

  let g = '';
  for (let i = 0; i < totalDays; i++) {
    const d = new Date(start.getTime() + i * D); const X = i * TL.scale;
    const wd = (d.getDay() + 6) % 7;
    if (wd >= 5) g += `<rect class="band-weekend" x="${X}" y="0" width="${TL.scale}" height="${Hh}"/>`;
    if (i === 0) g += `<rect class="band-today" x="${X}" y="0" width="${TL.scale}" height="${Hh}"/>`;
    g += `<line class="grid-day ${wd === 0 ? 'week' : ''}" x1="${X}" x2="${X}" y1="0" y2="${Hh}"/>`;
    const lbl = i === 0 ? '今天' : i === 1 ? '明天' : DAYS[wd];
    g += `<text class="ax-day ${i === 0 ? 'today' : ''}" x="${X + 7}" y="15">${lbl}<tspan class="d"> ${i < 2 ? DAYS[wd] + ' ' : ''}${fmtDate(d)}</tspan></text>`;
    for (const h of [6, 12, 18]) {
      const hx = X + h / 24 * TL.scale;
      g += `<line class="grid-hour" x1="${hx}" x2="${hx}" y1="${TL.AX - 6}" y2="${TL.AX}"/>`;
      if (showHours) g += `<text class="ax-hour" x="${hx + 2}" y="${TL.AX - 9}">${pad(h)}</text>`;
    }
  }
  g += `<line class="ax-base" x1="0" x2="${W}" y1="${TL.AX}" y2="${TL.AX}"/>`;
  g += `<rect class="past" x="0" y="${TL.AX}" width="${x(now)}" height="${Hh - TL.AX}"/>`;

  rows.forEach(row => {                       // 注意：泳道内部用 r 表示重置时刻，这里参数不能也叫 r
    if (row.type === 'head') {
      g += `<rect class="band-group" x="0" y="${row.y}" width="${W}" height="${TL.GH}" style="fill:color-mix(in oklab, ${provColor(row.provider)} 9%, var(--surface))"/>`;
      g += `<line class="lane-sep" x1="0" x2="${W}" y1="${row.y + TL.GH}" y2="${row.y + TL.GH}"/>`;
      return;
    }
    const a = row.a;
    const y0 = row.y, cy = y0 + 29, barY = y0 + 21, barH = 16, ly = y0 + 13;
    g += `<line class="lane-sep" x1="0" x2="${W}" y1="${y0 + TL.LH}" y2="${y0 + TL.LH}"/>`;
    if (a.expired) { g += `<text class="muted-text" x="10" y="${cy + 4}">订阅已于 ${fmtDT(a.subEnd)} 到期 · 之后有额度也不可用，续订后继续</text>`; return; }
    const endT = a.subEnd ? a.subEnd.getTime() : start.getTime() + totalDays * D;   // 到期即截止
    let lane = `<g class="lane s-${a.status}">`;
    if (a.windows.length) {
      lane += quotaLane(a, endT, cy, x, now);
    } else {
      if (a.last >= start) lane += `<path class="dia past-dia" d="${dia(x(a.last), cy)}"><title>${esc(a.name)} · 已于 ${fmtDT(a.last)} 重置</title></path>`;
      let wStart = a.last.getTime(), r = a.next.getTime(), idx = 0;
      while (wStart < endT) {
        const wEnd = Math.min(r, endT);
        const x1 = Math.max(0, x(wStart)), x2 = x(wEnd);
        lane += `<rect class="win ${idx === 0 ? 'cur' : 'future'}" x="${x1}" y="${barY}" width="${Math.max(0, x2 - x1)}" height="${barH}" rx="5"/>`;
        if (idx === 0) {                       // 当前周期标「已用 X%」：条够宽写在条里，不够宽写在条右侧
          const inside = x2 - x1 > 96;
          lane += `<text class="win-text" x="${inside ? x1 + (a.last >= start ? 14 : 8) : x2 + 12}" y="${cy + 4}">已用 ${a.usedEff}%</text>`;
        }
        if (r < endT) {
          const rx = x(r), flip = rx > W - 180;
          lane += `<path class="dia" d="${dia(rx, cy)}"><title>${esc(a.name)} · ${fmtReset(a)} 重置 · ${fmtCountdown(r - now)}</title></path>`;
          const txt = idx === 0 ? resetLabel(a.next, now) : `${fmtDate(new Date(r))} ${a.resetTime}`;
          lane += `<text class="rlabel" x="${flip ? rx - 9 : rx + 9}" y="${ly}" text-anchor="${flip ? 'end' : 'start'}">${txt}</text>`;
        }
        wStart = r; r += 7 * D; idx++;
      }
    }
    if (a.subEnd) {
      const ex = x(endT);
      lane += `<line class="exp" x1="${ex}" x2="${ex}" y1="${y0 + 6}" y2="${y0 + TL.LH - 6}"><title>${esc(a.name)} 订阅 ${fmtDT(a.subEnd)} 到期</title></line>`;
      lane += `<text class="exp-text" x="${ex - 5}" y="${ly}" text-anchor="end">到期 ${fmtDT(a.subEnd)}</text>`;
    }
    g += lane + `</g>`;
  });
  if (!lanes.length) g += `<text class="muted-text" x="10" y="${TL.AX + 30}">没有账号</text>`;

  const nx = x(now);
  g += `<line class="now" x1="${nx}" x2="${nx}" y1="0" y2="${Hh}"/>`;
  g += `<g class="chip now-chip" transform="translate(${nx + 4}, 23)"><rect rx="4" height="18" width="70"/><text x="6" y="13">现在 ${pad(now.getHours())}:${pad(now.getMinutes())}</text></g>`;
  g += `<g class="xh-g" style="display:none"><line class="xh" y1="0" y2="${Hh}"/><g class="chip xh-chip"><rect rx="4" height="18" width="100"/><text x="6" y="13"></text></g></g>`;

  const labels = rows.map(r => r.type === 'head'
    ? `<div class="tl-group" style="height:${TL.GH}px;background:color-mix(in oklab, ${provColor(r.provider)} 9%, var(--surface))"><i class="pdot" style="--pcolor:${provColor(r.provider)}"></i>${esc(r.provider)}<span class="n">${r.n}</span></div>`
    : `<div class="tl-label s-${r.a.status}" style="height:${TL.LH}px" data-goto="${r.a.id}">
      <div class="txt"><div class="nm">${esc(r.a.name)}<span class="own" title="${esc(ownerLabel(r.a))}">${esc(ownerLabel(r.a))}</span></div><div class="pv"><i class="pdot" style="--pcolor:${provColor(r.a.provider)}"></i>${esc(r.a.provider || '未填')}</div></div>
      ${r.a.expired ? `<span class="pill xs" style="margin-left:auto">${icon('ban', 'sm')}已到期</span>` : ''}
    </div>`).join('');

  host.innerHTML = `
    <div class="tl-head">
      <div><h2>重置与到期时间线</h2></div>
      <div class="tl-legend">
        <span><i class="lg-dia"></i>重置时刻（按状态着色）</span>
        <span><i class="lg-bar cur"></i>当前额度周期</span>
        <span><i class="lg-bar fut"></i>之后的周期</span>
        <span><i class="lg-exp"></i>订阅到期</span>
        <span><i class="lg-now"></i>现在</span>
      </div>
      <div class="tl-ctl">
        <button class="btn xs" data-tl="now">${icon('target', 'sm')}回到现在</button>
        <button class="icon-btn md" data-tl="zoom-" title="缩小">${icon('minus', 'sm')}</button>
        <span class="tl-scale">${TL.scale} px / 天</span>
        <button class="icon-btn md" data-tl="zoom+" title="放大">${icon('plus', 'sm')}</button>
      </div>
    </div>
    <div class="tl-scroll"><div class="tl tl-inner">
      <div class="tl-labels" style="width:${TL.LABEL_W}px"><div class="tl-corner" style="height:${TL.AX}px">账号 · 用户</div>${labels}</div>
      <svg width="${W}" height="${Hh}" viewBox="0 0 ${W} ${Hh}">${g}</svg>
    </div></div>`;

  host.querySelectorAll('svg g.chip').forEach(c => { const t = c.querySelector('text'); if (t.textContent) c.querySelector('rect').setAttribute('width', Math.ceil(t.getBBox().width) + 12); });
  const scroller = host.querySelector('.tl-scroll');
  scroller.scrollLeft = TL.pendingScroll ?? captured ?? 0;
  TL.pendingScroll = null;
}

/* ===================== 渲染：账号卡片 / 列表 ===================== */
function chipsHTML(a, compact = false) {
  const mk = (ic, text, title, copy) => `<button class="chip ${compact ? 'icon-only' : ''}" title="${esc(title)}（点击复制）" data-copy="${esc(copy)}">${icon(ic, 'sm')}${compact ? '' : esc(text)}</button>`;
  const chips = [];
  if (a.mailPlatform)  chips.push(mk('mail',    a.mailPlatform,  `邮件接码平台：${a.mailPlatform}`, a.mailPlatform));
  if (a.recoveryEmail) chips.push(mk('at',      a.recoveryEmail, `辅助邮箱：${a.recoveryEmail}`,    a.recoveryEmail));
  if (a.phone)         chips.push(mk('phone',   a.phone,         `手机号：${a.phone}`,              a.phone));
  if (a.smsPlatform)  chips.push(mk('message', a.smsPlatform,  `短信接码平台：${a.smsPlatform}`,  a.smsPlatform));
  if (a.totp)         chips.push(mk('shield',  '2FA',          `2FA：${a.totp}`,                 a.totp));
  return chips.join('');
}
function pwHTML(a) {
  const shown = revealed.has(a.id);
  return `<span class="chip pw ${shown ? 'shown' : ''}">${icon('key', 'sm')}${shown ? esc(a.password) : '••••••••'}</span>
    <button class="icon-btn" data-toggle-pw="${a.id}" title="${shown ? '隐藏密码' : '显示密码'}">${icon(shown ? 'eyeoff' : 'eye', 'sm')}</button>
    <button class="icon-btn" data-copy="${esc(a.password)}" title="复制密码">${icon('copy', 'sm')}</button>`;
}
const pillHTML = a => `<span class="pill">${icon(STATUS[a.status].icon, 'sm')}${STATUS[a.status].label}</span>`;
const provHTML = a => `<span class="prov" style="--pcolor:${provColor(a.provider)}"><i></i>${esc(a.provider || '未填')}</span>`;
const ownerHTML = a => `<span class="owners">${icon(a.owners.length > 1 ? 'users' : 'user', 'sm')}${esc(ownerLabel(a))}</span>`;
const tagHTML  = a => a.recommended ? `<span class="tag">${icon('star', 'sm')}建议优先</span>` : '';
function quotaHTML(a) {
  if (a.quotaConfigured == null) return '';
  const labels = a.windows.map(w => {
    const past = w.reset && w.reset <= Date.now();
    const remaining = past ? '待刷新' : `剩余 ${100 - w.used}%`;
    const reset = w.reset ? `${fmtDT(w.reset)} ${past ? '已过重置点' : '重置'}` : '重置时间未知';
    return `<div class="meta"><span>${esc(w.label)}</span><b>${remaining}</b><span class="spacer"></span>${reset}</div>`;
  });
  const hint = a.quotaConfigured ? a.quotaError : '';
  if (hint) {
    const checked = a.quotaCheckedAt && a.quotaConfigured ? ` · ${fmtRel(new Date(a.quotaCheckedAt))}尝试` : '';
    labels.push(`<div class="quota-warning">${icon('info', 'sm')}<span>${esc(hint)}${checked}</span></div>`);
  }
  const connected = a.quotaMode === 'oauth';
  const status = !a.quotaConfigured ? 'Codex 余量未配置' : `${esc(a.quotaPlan || 'Codex')} · ${connected ? '已授权' : '手动凭证'}`;
  labels.push(`<div class="quota-setup"><span>${status}</span><button class="btn xs" data-oauth="${a.id}" aria-haspopup="dialog">${icon('key', 'sm')}${connected ? '管理授权' : '授权 Codex'}</button></div>`);
  return `<div class="quota" title="${esc(a.quotaPlan || 'Codex')} · 已用额度取各周期中的最大值">${labels.join('')}</div>`;
}
function subLine(a) {
  if (!a.subEnd) return `<span class="faint">未填订阅开始日期</span>`;
  const range = `订阅 ${fmtDT(a.subStart)} 至 ${fmtDT(a.subEnd)}`;
  if (a.expired) return `${range}<span class="spacer"></span><span class="crit">已到期</span>`;
  if (a.expiringSoon) return `${range}<span class="spacer"></span><span class="pill xs s-low">${icon('alert', 'sm')}${a.daysLeft <= 1 ? '今天' : `${a.daysLeft} 天后`}到期</span>`;
  return `${range}<span class="spacer"></span><span class="faint">剩余 ${a.daysLeft} 天</span>`;
}
const ARCHIVE_TIP = '已封号、已到期的账号可以移到归档栏，之后随时移回';
function actionsHTML(a, compact = false) {
  const codex = a.quotaConfigured != null;
  let primary = codex ? `<button class="btn sm refresh" data-refresh="${a.id}"></button>` : '';
  if (a.expired) {
    if (session.isAdmin) primary += `<button class="btn sm" data-renew="${a.id}">${compact ? '' : icon('calendar', 'sm')}续订</button>`;
  } else if (a.inferredReset) {
    primary += `<button class="btn sm" data-confirm-reset="${a.id}">${compact ? '' : icon('check', 'sm')}确认已重置</button>`;
  } else if (!codex) {
    primary += `<button class="btn sm" data-quick="${a.id}">${compact ? '' : icon('gauge', 'sm')}更新额度</button>`;
  }
  if (!session.isAdmin) return primary;
  const edit = `<button class="btn sm ghost" data-edit="${a.id}">${compact ? '' : icon('edit', 'sm')}编辑</button>`;
  return compact
    ? `${primary}${edit}<button class="icon-btn" data-archive="${a.id}" title="归档：${ARCHIVE_TIP}">${icon('archive', 'sm')}</button>`
    : `<button class="btn sm ghost lead" data-archive="${a.id}" title="${ARCHIVE_TIP}">${icon('archive', 'sm')}归档</button>${primary}${edit}`;
}
function archivedActionsHTML(a, compact = false) {
  if (!session.isAdmin) return '';
  return `<button class="btn sm" data-unarchive="${a.id}" title="移回账号区，重新计入总览和时间线">${compact ? '' : icon('restore', 'sm')}移回</button>`
    + `<button class="btn sm ghost" data-edit="${a.id}">${compact ? '' : icon('edit', 'sm')}编辑</button>`;
}
const reasonOf = a => (ARCHIVE_REASONS[a.archiveReason] ? a.archiveReason : 'other');
const reasonHTML = a => `<span class="pill r-${reasonOf(a)}">${icon(ARCHIVE_REASONS[reasonOf(a)].icon, 'sm')}${ARCHIVE_REASONS[reasonOf(a)].label}</span>`;
const archivedAtOf = a => { const d = a.archivedAt ? new Date(a.archivedAt) : null; return d && !isNaN(d) ? d : null; };

function cardHTML(a) {
  const now = Date.now();
  return `<article class="card acct s-${a.status} ${a.recommended ? 'recommended' : ''}" data-id="${a.id}">
    <div class="head"><div class="who">${provHTML(a)}${tagHTML(a)}</div>${pillHTML(a)}</div>
    <div class="name">${esc(a.name)}</div>
    <div class="login">${esc(a.account)}<button class="icon-btn" data-copy="${esc(a.account)}" title="复制账号">${icon('copy', 'sm')}</button></div>
    ${session.isAdmin ? ownerHTML(a) : ''}
    <div>
      <div class="meter-row">
        <span class="big"><span class="pct">${a.usedEff}%</span><small>${a.status === 'stale' ? '上次' : ''}已用${a.inferredReset ? '（推断）' : ''}</small></span>
        <span class="right">${a.inferredReset ? `记录值 ${a.used}%` : (a.updated ? (a.windows.length ? '查询于 ' : '记录于 ') + fmtRel(a.updated) : '')}</span>
      </div>
      <div class="meter" ${a.expired ? '' : `data-drag="${a.id}" title="拖动或点击修改已用额度"`}><i style="width:${a.usedEff}%"></i></div>
    </div>
    ${quotaHTML(a)}
    ${a.windows.length ? '' : `<div class="meta">${icon('refresh', 'sm')}每${fmtReset(a)} 重置<span class="spacer"></span><span class="${a.expired ? 'faint' : ''}">${a.expired ? '已到期，不再重置' : fmtCountdown(a.next - now)}</span></div>`}
    <div class="meta">${icon('calendar', 'sm')}${subLine(a)}</div>
    ${a.notes ? `<div class="meta notes" title="${esc(a.notes)}">${icon('note', 'sm')}<span>${esc(a.notes)}</span></div>` : ''}
    ${a.inferredReset ? `<div class="note">${icon('info', 'sm')}<span>上次记录（${fmtRel(a.updated)}）早于最近一次重置 ${fmtDT(a.last)}，已按 0% 显示。确认后将已用额度记为 0%。</span></div>` : ''}
    <div class="creds">${pwHTML(a)}${chipsHTML(a)}</div>
    <div class="actions">${actionsHTML(a)}</div>
  </article>`;
}
function tableHTML(list) {
  const now = Date.now();
  const row = a => `<tr class="s-${a.status} ${a.recommended ? 'recommended' : ''}" data-id="${a.id}">
      <td class="strong">${esc(a.name)}${tagHTML(a)}${session.isAdmin ? ownerHTML(a) : ''}</td>
      <td>${provHTML(a)}</td>
      <td class="mono">${esc(a.account)}<button class="icon-btn" data-copy="${esc(a.account)}" title="复制账号">${icon('copy', 'sm')}</button></td>
      <td class="num"><span class="mini"><span class="meter" ${a.expired ? '' : `data-drag="${a.id}" title="拖动或点击修改已用额度"`}><i style="width:${a.usedEff}%"></i></span><b class="pct">${a.usedEff}%</b></span></td>
      <td>${pillHTML(a)}</td>
      <td>${a.windows.length ? '' : fmtReset(a)}${quotaHTML(a)}</td>
      <td class="num">${a.expired || !a.next ? '<span class="muted">—</span>' : fmtCountdown(a.next - now)}</td>
      <td class="num">${a.subEnd ? fmtDT(a.subEnd) + (a.expired ? ' <span style="color:var(--crit);font-weight:600">已到期</span>' : ` <span class="muted">${a.daysLeft} 天后</span>`) : '—'}</td>
      <td class="mono">${pwHTML(a)}</td>
      <td>${chipsHTML(a, true) || '<span class="muted">—</span>'}</td>
      <td class="notes" title="${esc(a.notes)}">${esc(a.notes) || '<span class="muted">—</span>'}</td>
      <td>${actionsHTML(a, true)}</td>
    </tr>`;
  return `<div class="card table-wrap"><table class="list">
    <thead><tr><th>账号显示名</th><th>服务商</th><th>账号</th><th>已用额度</th><th>状态</th><th>余量与重置时间</th><th>下次重置</th><th>订阅到期</th><th>密码</th><th>附加</th><th>备注</th><th></th></tr></thead>
    <tbody>${list.map(row).join('')}</tbody></table></div>`;
}

/* ===================== 渲染：归档栏 ===================== */
function archivedCardHTML(a) {
  const at = archivedAtOf(a);
  return `<article class="card acct archived" data-id="${a.id}">
    <div class="head"><div class="who">${provHTML(a)}${ownerHTML(a)}</div>${reasonHTML(a)}</div>
    <div class="name">${esc(a.name)}</div>
    <div class="login">${esc(a.account)}<button class="icon-btn" data-copy="${esc(a.account)}" title="复制账号">${icon('copy', 'sm')}</button></div>
    <div class="meta">${icon('archive', 'sm')}${at ? `${fmtFull(at)} 归档<span class="spacer"></span><span class="faint">${fmtRel(at)}</span>` : '已归档'}</div>
    <div class="meta">${icon('calendar', 'sm')}${subLine(a)}</div>
    ${a.notes ? `<div class="meta notes" title="${esc(a.notes)}">${icon('note', 'sm')}<span>${esc(a.notes)}</span></div>` : ''}
    <div class="creds">${pwHTML(a)}${chipsHTML(a)}</div>
    <div class="actions">${archivedActionsHTML(a)}</div>
  </article>`;
}
function archivedTableHTML(list) {
  const row = a => { const at = archivedAtOf(a); return `<tr class="archived" data-id="${a.id}">
      <td class="strong">${esc(a.name)}</td>
      <td>${provHTML(a)}</td>
      <td>${ownerHTML(a)}</td>
      <td class="mono">${esc(a.account)}<button class="icon-btn" data-copy="${esc(a.account)}" title="复制账号">${icon('copy', 'sm')}</button></td>
      <td>${reasonHTML(a)}</td>
      <td class="num">${at ? `${fmtFull(at)} <span class="muted">${fmtRel(at)}</span>` : '<span class="muted">—</span>'}</td>
      <td class="num">${a.subEnd ? fmtFull(a.subEnd) + (a.expired ? ' <span class="muted">已到期</span>' : ` <span class="muted">${a.daysLeft} 天后</span>`) : '—'}</td>
      <td class="mono">${pwHTML(a)}</td>
      <td>${chipsHTML(a, true) || '<span class="muted">—</span>'}</td>
      <td class="notes" title="${esc(a.notes)}">${esc(a.notes) || '<span class="muted">—</span>'}</td>
      <td>${archivedActionsHTML(a, true)}</td>
    </tr>`; };
  return `<div class="card table-wrap"><table class="list">
    <thead><tr><th>账号显示名</th><th>服务商</th><th>用户</th><th>账号</th><th>归档原因</th><th>归档时间</th><th>订阅到期</th><th>密码</th><th>附加</th><th>备注</th><th></th></tr></thead>
    <tbody>${list.map(row).join('')}</tbody></table></div>`;
}
function renderArchive(list) {                             // 和总览、账号区一样只看当前筛选下的账号，别人的归档不计数也不显示
  const host = document.getElementById('archive');
  host.hidden = !list.length;                               // 当前筛选下一个归档的都没有时整栏不显示
  if (!list.length) { host.innerHTML = ''; return; }
  const parts = Object.keys(ARCHIVE_REASONS).map(k => [k, list.filter(a => reasonOf(a) === k).length]).filter(([, n]) => n)
    .map(([k, n]) => `${ARCHIVE_REASONS[k].label} ${n}`);
  const body = view === 'cards' ? `<div class="grid">${list.map(archivedCardHTML).join('')}</div>` : archivedTableHTML(list);
  host.innerHTML = `
    <button type="button" class="archive-head" data-archive-toggle aria-expanded="${archiveOpen}" aria-controls="archiveBody">
      ${icon('chevron', 'sm')}<h2>归档</h2><span class="count">${[`${list.length} 个`, ...parts].join(' · ')}</span>
      <span class="hint">已归档的账号不计入总览和时间线，停止自动查询</span>
    </button>
    <div id="archiveBody" ${archiveOpen ? '' : 'hidden'}>${archiveOpen ? body : ''}</div>`;
}

function renderFilters() {
  const owners = [...new Set([...(session.users || []), ...accounts.flatMap(a => a.owners)])].sort();
  const provs = [...new Set(accounts.map(a => a.provider).filter(Boolean))].sort(cmpProvider);
  if (!session.isAdmin || !owners.includes(filterOwner)) filterOwner = '';
  if (filterProvider && !provs.includes(filterProvider)) {   // 升级前收藏的 ?provider=Claude 对应现在的 Claude 20X
    const legacy = `${filterProvider} ${DEFAULT_TIER}`.toLowerCase();
    filterProvider = provs.find(p => p.toLowerCase() === legacy) || '';
  }
  syncUrl();
  document.getElementById('ownerControl').hidden = !session.isAdmin;
  document.getElementById('ownerFilter').innerHTML = `<option value="">全部</option>` + owners.map(o => `<option value="${esc(o)}" ${o === filterOwner ? 'selected' : ''}>${esc(o)}</option>`).join('');
  document.getElementById('provFilter').innerHTML = `<option value="">全部</option>` + provs.map(p => `<option value="${esc(p)}" ${p === filterProvider ? 'selected' : ''}>${esc(p)}</option>`).join('');
  document.getElementById('providers').innerHTML = [...new Set([...PROVIDER_PRESETS, ...provs])].sort(cmpProvider).map(p => `<option value="${esc(p)}">`).join('');
}
function renderProfile() {
  const btn = document.getElementById('profileBtn');
  btn.hidden = document.getElementById('logoutForm').hidden = !session.authEnabled;
  btn.title = session.isAdmin ? '账户管理 · 修改密码 / 新建用户' : '修改密码';
  btn.innerHTML = icon(session.isAdmin ? 'users' : 'user', 'sm') + `<span>${esc(session.username)}</span>` + icon('chevron', 'sm');
  document.getElementById('addBtn').hidden = !session.isAdmin;
}
function render() {
  if (!session || drag) return;
  refreshProviderOrder();
  renderFilters();
  const list = sortedList();
  renderOverview(list);
  renderTimeline(list);
  const archived = archivedList();
  document.getElementById('countLabel').textContent = `${list.length} 个` + (filterOwner ? ` · ${filterOwner}` : '')
    + (archived.length ? ` · 另有 ${archived.length} 个已归档` : '');
  renderProfile();
  renderArchive(archived);
  const host = document.getElementById('accounts');
  if (!list.length) {
    const msg = !accounts.length ? (session.isAdmin ? '还没有账号，点右上角「新增账号」开始' : '还没有分配给你的账号，请联系管理员')
      : archived.length ? `${filterOwner || filterProvider ? '当前筛选下' : ''}没有在用的账号，${archived.length} 个在下面的归档栏里`
      : '当前筛选下没有账号';
    host.innerHTML = `<div class="card empty">${msg}</div>`;
  } else {
    host.innerHTML = view === 'cards' ? `<div class="grid">${list.map(cardHTML).join('')}</div>` : tableHTML(list);
  }
  renderRefreshButtons();
}

/* ===================== 交互 ===================== */
let toastTimer;
function toast(msg) {
  const t = document.getElementById('toast');
  t.textContent = msg; t.classList.add('show');
  clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.remove('show'), msg.length > 16 ? 4000 : 1800);
}
function legacyCopy(text) {
  // navigator.clipboard 只在 HTTPS / localhost 可用；局域网明文 HTTP 下用传统办法：临时文本框选中后 execCommand('copy')
  const ta = document.createElement('textarea');
  ta.value = text; ta.setAttribute('readonly', '');
  ta.style.cssText = 'position:fixed;top:-1000px;left:0;opacity:0';
  // 模态框之外的元素不可聚焦，临时文本框也需要放在当前模态框里。
  const active = document.activeElement;
  (document.querySelector('dialog[open]') || document.body).appendChild(ta);
  ta.select(); ta.setSelectionRange(0, text.length);
  let ok = false;
  try { ok = document.execCommand('copy'); } catch { ok = false; }
  ta.remove();
  active?.focus({ preventScroll: true });
  return ok;
}
function copyText(text, feedback = toast) {
  const done = () => feedback('已复制');
  const fail = () => feedback('复制失败，请手动选择');
  if (navigator.clipboard && window.isSecureContext) {
    navigator.clipboard.writeText(text).then(done, () => (legacyCopy(text) ? done() : fail()));
  } else {
    legacyCopy(text) ? done() : fail();
  }
}
function busy(btn, on) { if (btn) { btn.disabled = on; btn.style.opacity = on ? .6 : ''; } }

const editor = document.getElementById('editor'), editorForm = document.getElementById('editorForm');
const quick = document.getElementById('quick'), quickForm = document.getElementById('quickForm');
const profile = document.getElementById('profile'), profileForm = document.getElementById('profileForm');
const credentials = document.getElementById('credentials'), credentialsForm = document.getElementById('credentialsForm');
const oauth = document.getElementById('oauth');

for (const form of [credentialsForm, editorForm, oauth]) {
  form.closest('dialog').addEventListener('cancel', e => { if (form.inert) e.preventDefault(); });
}
credentials.addEventListener('close', () => credentialsForm.reset());
window.addEventListener('pagehide', () => {
  credentialsForm.reset();
  stopDeviceLogin(true);
});

const oauthStart = document.getElementById('oauthStart'), oauthManual = document.getElementById('oauthManual');
const oauthDisconnect = document.getElementById('oauthDisconnect'), oauthCopy = document.getElementById('oauthCopy');
const oauthExport = document.getElementById('oauthExport');
const oauthDevice = document.getElementById('oauthDevice'), oauthLink = document.getElementById('oauthLink');
const oauthCode = document.getElementById('oauthCode'), oauthTime = document.getElementById('oauthTime');
const oauthStatus = document.getElementById('oauthStatus'), oauthError = oauth.querySelector('.form-error');
let deviceLogin = null;

function openOAuth(id) {
  const a = accounts.find(a => a.id === id);
  if (!a || a.archived || a.quotaConfigured == null || oauth.inert) return;
  stopDeviceLogin(true);
  oauth.dataset.id = id;
  document.getElementById('oauthLogin').textContent = a.account;
  oauthError.textContent = '';
  renderOAuth(a);
  oauth.showModal();
  oauthStart.focus();
}

// 定时刷新或切回看板时，避免继续操作已移除、换邮箱或改用独立授权的账号。
function syncQuotaDialogs() {
  const available = (id, email) => accounts.find(a => a.id === +id && !a.archived && a.quotaConfigured != null && a.account === email);
  if (credentials.open && !credentialsForm.inert) {
    const a = available(credentialsForm.dataset.id, document.getElementById('credentialLogin').textContent);
    if (!a || a.quotaMode === 'oauth') {
      credentials.close();
      toast('账号或授权状态已变更，请重新确认');
    }
  }
  if (!oauth.open || oauth.inert) return;
  const a = available(oauth.dataset.id, document.getElementById('oauthLogin').textContent);
  if (!a) {
    oauth.close();
    toast('账号已变更，请重新确认');
    return;
  }
  renderOAuth(a);
}
function renderOAuth(a) {
  const connected = a.quotaMode === 'oauth';
  document.getElementById('oauthTitle').textContent = connected ? '管理 Codex 授权' : '授权 Codex';
  document.getElementById('oauthName').textContent = a.name;
  const mode = document.getElementById('oauthMode');
  mode.hidden = !!deviceLogin || !a.quotaConfigured;
  mode.textContent = connected ? '已授权。如需改用手动凭证，请先断开授权。' : '当前使用手动凭证。授权后将优先使用独立登录，原凭证会保留。';
  oauthManual.hidden = !!deviceLogin || connected;
  oauthManual.textContent = a.quotaConfigured ? '更新手动凭证' : '手动配置凭证';
  oauthDisconnect.hidden = !!deviceLogin || !connected;
  oauthExport.hidden = !!deviceLogin || !connected || !session?.isAdmin;
  oauthStart.hidden = !!deviceLogin;
  oauthStart.textContent = connected ? '重新授权' : '获取设备码';
  document.getElementById('oauthWait').hidden = document.getElementById('oauthCancel').hidden = !deviceLogin;
}

function cancelDeviceLogin(login) {
  const { id, loginId } = login;
  if (!loginId || login.cancelled) return;
  login.cancelled = true;
  void api('POST', `/api/accounts/${id}/oauth/cancel`, { loginId }, { keepalive: true })
    .then(result => {
      // 用户点击取消时，服务器可能已经完成了授权。
      if (result?.status === 'success') {
        void load();
        toast('Codex 授权已在取消前完成，可在「管理授权」中断开');
      }
    })
    .catch(() => toast('未能确认取消结果，请勿继续使用该设备码'));
}
function clearDeviceCode() {
  oauthDevice.hidden = true;
  oauthLink.removeAttribute('href');
  oauthLink.textContent = oauthCode.textContent = oauthTime.textContent = '';
}
function stopDeviceLogin(cancel) {
  const login = deviceLogin;
  deviceLogin = null;
  clearDeviceCode();
  if (!login) return;
  clearTimeout(login.poll);
  clearInterval(login.clock);
  if (cancel) cancelDeviceLogin(login);
}
oauth.addEventListener('close', () => { if (!oauth.open) stopDeviceLogin(true); });
oauthManual.addEventListener('click', () => {
  oauth.close();
  openCredentials(+oauth.dataset.id);
});
oauthCopy.addEventListener('click', () => {
  const login = deviceLogin;
  if (!login || !oauthCode.textContent) return;
  copyText(oauthCode.textContent, msg => { if (login === deviceLogin) oauthCopy.textContent = msg; });
});

async function finishOAuth(message) {
  oauth.close();
  toast(await load() ? message : `${message}，请刷新页面查看最新状态`);
}
function failDeviceLogin(message, cancel) {
  stopDeviceLogin(cancel);
  syncQuotaDialogs();
  oauthError.textContent = message;
  oauthStart.focus();
}
async function pollDeviceLogin(login) {
  if (!oauth.open || login !== deviceLogin) return;
  let result;
  try {
    result = await api('POST', `/api/accounts/${login.id}/oauth/status`, { loginId: login.loginId });
  } catch (err) {
    if (!oauth.open || login !== deviceLogin) return;
    if (err instanceof TypeError && Date.now() < login.expiresAt) {
      oauthStatus.textContent = '网络异常，正在重试…';
      login.poll = setTimeout(() => pollDeviceLogin(login), 2500);
      return;
    }
    return failDeviceLogin(`无法确认授权结果，${err.message}`, true);
  }
  if (!oauth.open || login !== deviceLogin) return;
  if (result?.status === 'success') {
    stopDeviceLogin(false);
    return finishOAuth('Codex 授权成功，请手动刷新余量');
  }
  if (result?.status === 'pending' && Date.now() < login.expiresAt) {
    oauthStatus.textContent = '等待授权…';
    login.poll = setTimeout(() => pollDeviceLogin(login), 2500);
    return;
  }
  if (result?.status === 'pending' || result?.status === 'expired') {
    return failDeviceLogin('设备码已过期，请重新获取。', result.status === 'pending');
  }
  if (result?.status === 'cancelled') return failDeviceLogin('本次授权已取消。', false);
  failDeviceLogin(result?.error || '授权失败，请重试。', result?.status !== 'failed');
}

oauthStart.addEventListener('click', async () => {
  if (deviceLogin) return;
  const login = deviceLogin = { id: +oauth.dataset.id };
  oauthError.textContent = '';
  oauthStatus.textContent = '正在获取设备码…';
  syncQuotaDialogs();
  try {
    const data = await api('POST', `/api/accounts/${login.id}/oauth/start`, {});
    if (typeof data?.loginId === 'string') login.loginId = data.loginId;
    // 请求返回时用户可能已关闭弹窗，或已为另一个账号发起授权。
    if (!oauth.open || login !== deviceLogin) return cancelDeviceLogin(login);
    if (!login.loginId || typeof data.userCode !== 'string' || !/^[A-Za-z0-9-]{6,32}$/.test(data.userCode) ||
        !Number.isFinite(data.expiresIn) || data.expiresIn <= 0 ||
        !['https://auth.openai.com/codex/device', 'https://auth.openai.com/codex/device/'].includes(data.verificationUrl)) {
      return failDeviceLogin('授权链接或设备码无效，请重新获取。', true);
    }
    oauthLink.href = oauthLink.textContent = data.verificationUrl;
    oauthCode.textContent = data.userCode;
    oauthCopy.textContent = '复制设备码';
    oauthDevice.hidden = false;
    oauthCopy.focus();
    oauthStatus.textContent = '等待授权…';
    login.expiresAt = Date.now() + data.expiresIn * 1000;
    const tick = () => {
      const left = Math.ceil((login.expiresAt - Date.now()) / 1000);
      if (left > 0) {
        oauthTime.textContent = `${pad(Math.floor(left / 60))}:${pad(left % 60)} 后过期`;
      } else {
        clearInterval(login.clock);
        clearDeviceCode();
        oauthStatus.textContent = '正在确认授权结果…';
      }
    };
    tick();
    login.clock = setInterval(tick, 1000);
    login.poll = setTimeout(() => pollDeviceLogin(login), 2500);
  } catch (err) {
    if (oauth.open && login === deviceLogin) failDeviceLogin(`获取设备码失败，${err.message}`, true);
  }
});

oauthExport.addEventListener('click', async () => {
  const email = document.getElementById('oauthLogin').textContent;
  if (!confirm(`确定复制 ${email} 的 Codex 授权文件到剪切板？\n\n内容等同于该账号的登录凭据，可导入其他设备使用，请勿粘贴到不可信页面或分享给他人。`)) return;
  oauthError.textContent = '';
  busy(oauthExport, true);
  oauthExport.textContent = '正在读取…';
  let copied = false;
  try {
    const data = await api('POST', `/api/accounts/${oauth.dataset.id}/oauth/export`, {});
    if (typeof data?.content !== 'string' || !data.content) throw new Error('授权文件内容为空');
    copyText(data.content, msg => {
      copied = true;
      oauthExport.textContent = msg;
      toast(msg);
      setTimeout(() => { if (!oauthExport.disabled) oauthExport.textContent = '复制授权'; }, 1600);
    });
  } catch (err) {
    oauthError.textContent = `复制授权失败，${err.message}`;
  } finally {
    busy(oauthExport, false);
    if (!copied) oauthExport.textContent = '复制授权';
  }
});
oauthDisconnect.addEventListener('click', async () => {
  const email = document.getElementById('oauthLogin').textContent;
  if (!confirm(`确定断开 ${email} 的 Codex 授权？\n\n服务器将退出该账号的独立登录，所有共享此账号的用户都会受影响。如已保存手动凭证，看板将恢复使用它。`)) return;
  oauthError.textContent = '';
  oauth.inert = true;
  oauthDisconnect.textContent = '正在断开…';
  try {
    await api('POST', `/api/accounts/${oauth.dataset.id}/oauth/disconnect`, {});
    await finishOAuth('已断开 Codex 授权');
  } catch (err) {
    oauthError.textContent = `断开授权失败，${err.message}`;
  } finally {
    oauth.inert = false;
    oauthDisconnect.textContent = '断开授权';
    syncQuotaDialogs();
  }
});

function openCredentials(id) {
  const a = accounts.find(a => a.id === id);
  if (!a || a.archived || a.quotaConfigured == null || a.quotaMode === 'oauth') return;
  credentialsForm.reset();
  credentialsForm.dataset.id = id;
  document.getElementById('credentialsTitle').textContent = a.quotaConfigured ? '更新 Codex 凭证' : '配置 Codex 凭证';
  document.getElementById('credentialName').textContent = a.name;
  document.getElementById('credentialLogin').textContent = a.account;
  credentialsForm.querySelector('.credential-status').textContent = a.quotaConfigured
    ? '新凭证将替换原凭证，保存后不再显示。' : '只需填写这两项，保存后不再显示凭证。';
  credentialsForm.querySelector('.form-error').textContent = '';
  credentials.showModal();
  credentialsForm.elements.accessToken.focus();
}
credentialsForm.addEventListener('submit', async e => {
  e.preventDefault();
  const error = credentialsForm.querySelector('.form-error');
  error.textContent = '';
  try {
    const id = credentialsForm.dataset.id;
    const accessToken = credentialsForm.elements.accessToken.value.trim();
    const accountId = credentialsForm.elements.accountId.value.trim();
    if (!accessToken || !accountId) throw new Error('请同时填写 Access Token 和 Account ID');
    if (/[{}\s]/.test(accessToken + accountId)) throw new Error('请分别填写两个字段的值，请勿粘贴完整文件');
    credentialsForm.reset();
    credentialsForm.inert = true;
    await api('POST', `/api/accounts/${id}/credentials`, { accessToken, accountId });
    credentials.close();
    toast((await load()) ? '凭证已保存，请手动刷新余量' : '凭证已保存，请刷新页面查看');
  } catch (err) {
    error.textContent = err.message;
  } finally { credentialsForm.inert = false; }
});

function setProfileMode(create) {
  const f = profileForm.elements;
  profileForm.reset();
  profileForm.querySelector('.form-error').textContent = '';
  profileForm.querySelector('#profileActions').hidden = !session.isAdmin;
  profileForm.querySelectorAll('[data-mode]').forEach(b => {
    const active = (b.dataset.mode === 'create') === create;
    b.classList.toggle('active', active);
    b.setAttribute('aria-pressed', active);
  });
  document.getElementById('profileTitle').textContent = `${session.isAdmin ? '账户管理' : '修改密码'} · ${session.username}`;
  f.username.closest('label').hidden = f.username.disabled = !create;
  f.currentPassword.closest('label').hidden = f.currentPassword.disabled = create;
  document.getElementById('passwordLabel').textContent = create ? '初始密码' : '新密码';
  profileForm.querySelector('button[type=submit]').textContent = create ? '新建用户' : '保存密码';
  if (!profile.open) profile.showModal();
  (create ? f.username : f.currentPassword).focus();
}
document.getElementById('profileBtn').addEventListener('click', () => setProfileMode(false));
profileForm.querySelectorAll('[data-mode]').forEach(b => b.addEventListener('click', () => setProfileMode(b.dataset.mode === 'create')));
profile.addEventListener('close', () => profileForm.reset());
profileForm.addEventListener('submit', async e => {
  e.preventDefault();
  const f = profileForm.elements;
  const error = profileForm.querySelector('.form-error');
  const newPassword = f.newPassword.value;
  if (newPassword !== f.confirmPassword.value) {
    error.textContent = '两次输入的密码不一致';
    return f.confirmPassword.focus();
  }
  const create = !f.username.disabled;
  const username = f.username.value.trim().toLowerCase();
  const controls = profileForm.querySelectorAll('[data-mode],button[type=submit]');
  controls.forEach(b => busy(b, true));
  error.textContent = '';
  try {
    if (create) {
      const data = await api('POST', '/api/users', { username, password: newPassword });
      loadVersion++;
      session.users = data.users;
      renderFilters();
    } else {
      await api('POST', '/api/password', { currentPassword: f.currentPassword.value, newPassword });
    }
    profile.close();
    toast(create ? `已新建用户 ${username}，可在编辑账号时分配` : '登录密码已修改');
  } catch (err) {
    error.textContent = err.message;
  } finally { controls.forEach(b => busy(b, false)); }
});

function renderOwnerChoices(account) {
  const host = document.getElementById('owners');
  const selected = account ? account.owners : [session.users.includes(filterOwner) ? filterOwner : session.username];
  const required = !account || selected.length > 0;
  document.getElementById('ownersRequired').hidden = !required;
  document.getElementById('ownersHelp').textContent = required
    ? '至少勾选一位用户。所选用户可以查看账号和密码。'
    : '此账号尚未分配，留空时仅管理员可见。';
  // 尚未注册的旧标签只允许原账号保留或去掉。
  const choices = account ? [...new Set([...session.users, ...selected])] : session.users;
  host.innerHTML = choices.map(u =>
    `<label><input type="checkbox" name="owners" value="${esc(u)}" ${selected.includes(u) ? 'checked' : ''}>${esc(u)}${session.users.includes(u) ? '' : '（未注册）'}</label>`
  ).join('');
  const first = host.querySelector('input');
  host.onchange = () => first.setCustomValidity(required && !host.querySelector(':checked') ? '请至少勾选一位所属用户' : '');
  host.onchange();
}

function openEditor(id, opts = {}) {
  const a = id ? accounts.find(x => x.id === id) : null;
  const f = editorForm.elements;
  editorForm.reset();
  document.getElementById('editorTitle').textContent = a ? (opts.renew ? `续订 · ${a.name}` : `编辑账号 · ${a.name}${a.archived ? '（已归档）' : ''}`) : '新增账号';
  editorForm.querySelector('.form-error').textContent = '';
  renderOwnerChoices(a);
  f.name.value = a?.name || ''; f.provider.value = a?.provider || ''; f.account.value = a?.account || ''; f.password.value = a?.password || '';
  f.resetDay.value = a?.resetDay || 1; f.resetTime.value = a?.resetTime || '08:00';
  f.subStart.value = opts.renew || !a?.subStart ? nowLocalStr() : toLocalInput(a.subStart);
  f.used.value = f.usedRange.value = a && !opts.renew ? a.used : 0;
  editorForm.dataset.initialUsed = a?.used ?? 0;
  f.notes.value = a?.notes || '';
  f.mailPlatform.value = a?.mailPlatform || ''; f.recoveryEmail.value = a?.recoveryEmail || ''; f.phone.value = a?.phone || ''; f.smsPlatform.value = a?.smsPlatform || ''; f.totp.value = a?.totp || '';
  f.password.type = 'password';
  document.getElementById('optional').open = !!(a && (a.mailPlatform || a.recoveryEmail || a.phone || a.smsPlatform || a.totp));
  document.getElementById('editorDelete').hidden = !a;
  editorForm.dataset.id = a ? a.id : '';
  editor.showModal();
  if (opts.renew) f.subStart.focus();
}
editorForm.addEventListener('submit', async e => {
  e.preventDefault();
  if (!editorForm.reportValidity()) return;
  const f = editorForm.elements;
  const data = {
    owners: [...editorForm.querySelectorAll('input[name=owners]:checked')].map(box => box.value),
    name: f.name.value.trim(), provider: f.provider.value.trim(), account: f.account.value.trim(), password: f.password.value,
    resetDay: +f.resetDay.value, resetTime: f.resetTime.value, subStart: f.subStart.value,
    used: Math.min(100, Math.max(0, +f.used.value || 0)), notes: f.notes.value.trim(),
    mailPlatform: f.mailPlatform.value.trim(), recoveryEmail: f.recoveryEmail.value.trim(), phone: f.phone.value.trim(), smsPlatform: f.smsPlatform.value.trim(), totp: f.totp.value.trim(),
  };
  const id = +editorForm.dataset.id;
  if (id && data.used === +editorForm.dataset.initialUsed) delete data.used;  // 编辑时后台可能已刷新，保留服务端最新读数
  const btn = editorForm.querySelector('button[type=submit]');
  const error = editorForm.querySelector('.form-error');
  error.textContent = '';
  try {
    busy(btn, true);
    editorForm.inert = true;
    await saveAccount(id, data);
    editor.close();
    toast('已保存');
  } catch (err) {
    error.textContent = `保存失败：${err.message}`;
    error.scrollIntoView({ block: 'nearest' });
  } finally { busy(btn, false); editorForm.inert = false; }
});
document.getElementById('editorDelete').addEventListener('click', async () => {
  const id = +editorForm.dataset.id;
  const a = accounts.find(x => x.id === id);
  if (!a || !confirm(`删除账号「${a.name}」？此操作不可恢复。`)) return;
  try { await deleteAccount(id); editor.close(); toast('已删除'); }
  catch (err) { toast(`删除失败：${err.message}`); }
});
editorForm.querySelector('[data-eye]').addEventListener('click', () => {
  const p = editorForm.elements.password; p.type = p.type === 'password' ? 'text' : 'password';
});
for (const form of [editorForm, quickForm]) {           // 滑块与数字联动
  const r = form.elements.usedRange, n = form.elements.used;
  const sync = v => { r.value = n.value = v; if (form === quickForm) document.getElementById('quickValue').textContent = v; };
  r.addEventListener('input', () => sync(r.value));
  n.addEventListener('input', () => sync(Math.min(100, Math.max(0, +n.value || 0))));
}

function openQuick(id) {
  const a = accounts.find(x => x.id === id);
  if (!a) return;
  document.getElementById('quickTitle').textContent = `更新已用额度 · ${a.name}`;
  quickForm.elements.used.value = quickForm.elements.usedRange.value = a.used;
  document.getElementById('quickValue').textContent = a.used;
  quickForm.dataset.id = id;
  quick.showModal();
}
async function applyUsed(id, used, msg) {
  try { await setUsed(id, used); toast(msg); }
  catch (err) { render(); toast(`更新失败：${err.message}`); }
}
quickForm.addEventListener('submit', e => {
  e.preventDefault();
  quick.close();
  applyUsed(+quickForm.dataset.id, Math.min(100, Math.max(0, +quickForm.elements.used.value || 0)), '额度已更新');
});
document.getElementById('quickZero').addEventListener('click', () => {
  quick.close();
  applyUsed(+quickForm.dataset.id, 0, '已记为 0%');
});

const archiveDlg = document.getElementById('archiveDlg'), archiveForm = document.getElementById('archiveForm');
function openArchive(id) {
  const a = accounts.find(x => x.id === id);
  if (!a) return;
  document.getElementById('archiveTitle').textContent = `归档 · ${a.name}`;
  archiveForm.elements.reason.value = derive(a).expired ? 'expired' : 'banned';   // 已到期的默认选「已到期」，其余默认「已封号」
  archiveForm.dataset.id = id;
  archiveDlg.showModal();
}
archiveForm.addEventListener('submit', e => {
  e.preventDefault();
  archiveDlg.close();
  setArchived(+archiveForm.dataset.id, true, archiveForm.elements.reason.value);
});

document.addEventListener('click', e => {
  const t = e.target.closest('[data-oauth],[data-refresh],[data-copy],[data-toggle-pw],[data-quick],[data-edit],[data-renew],[data-confirm-reset],[data-archive],[data-unarchive],[data-archive-toggle],[data-goto],[data-close],[data-tl]');
  if (!t) return;
  if (t.dataset.oauth)            return openOAuth(+t.dataset.oauth);
  if (t.dataset.refresh)          return refreshQuota(t.dataset.refresh);
  if (t.dataset.copy != null)     return copyText(t.dataset.copy);
  if (t.dataset.togglePw)         { const id = +t.dataset.togglePw; revealed.has(id) ? revealed.delete(id) : revealed.add(id); return render(); }
  if (t.dataset.quick)            return openQuick(+t.dataset.quick);
  if (t.dataset.edit)             return openEditor(+t.dataset.edit);
  if (t.dataset.renew)            return openEditor(+t.dataset.renew, { renew: true });
  if (t.dataset.confirmReset)     return applyUsed(+t.dataset.confirmReset, 0, '已确认重置，记为 0%');
  if (t.dataset.archive)          return openArchive(+t.dataset.archive);
  if (t.dataset.unarchive)        return setArchived(+t.dataset.unarchive, false);
  if (t.dataset.archiveToggle != null) { archiveOpen = !archiveOpen; savePrefs(); return render(); }
  if (t.dataset.close)            return document.getElementById(t.dataset.close).close();
  if (t.dataset.tl) {
    const scroller = document.querySelector('.tl-scroll');
    if (!scroller) return;
    if (t.dataset.tl === 'now') { scroller.scrollTo({ left: 0, behavior: 'auto' }); return; }   // 时间轴从今天 0 点起画，「现在」一定在第一天里：回到起点即可
    const i = SCALES.indexOf(TL.scale), ni = Math.min(SCALES.length - 1, Math.max(0, i + (t.dataset.tl === 'zoom+' ? 1 : -1)));
    if (ni === i) return;
    const leftDays = scroller.scrollLeft / TL.scale;          // 保持左边缘对应的时刻不变
    TL.scale = SCALES[ni]; TL.pendingScroll = leftDays * TL.scale;
    return render();
  }
  if (t.dataset.goto) {
    const el = document.querySelector(`.acct[data-id="${t.dataset.goto}"], tr[data-id="${t.dataset.goto}"]`);
    if (el) { el.scrollIntoView({ behavior: 'smooth', block: 'center' }); el.classList.add('flash'); setTimeout(() => el.classList.remove('flash'), 1200); }
  }
});
// 进度条拖动 / 点击直接改已用额度：拖动时实时显示，松手后保存
let drag = null;
function dragValue(d, clientX) { return Math.max(0, Math.min(100, Math.round((clientX - d.rect.left) / d.rect.width * 100))); }
function dragApply(d, v) {
  d.value = v;
  d.fill.style.width = v + '%';
  if (d.pct) d.pct.textContent = v + '%';
}
document.addEventListener('pointerdown', e => {
  const m = e.target.closest('.meter[data-drag]');
  if (!m || e.button !== 0) return;
  e.preventDefault();
  const id = +m.dataset.drag;
  const host = m.closest('.acct, tr');
  drag = { id, m, fill: m.querySelector('i'), pct: host ? host.querySelector('.pct') : null, rect: m.getBoundingClientRect(),
           start: (accounts.find(a => a.id === id) || {}).used, value: 0 };
  m.classList.add('dragging');
  try { m.setPointerCapture(e.pointerId); } catch { /* ignore */ }
  dragApply(drag, dragValue(drag, e.clientX));
});
document.addEventListener('pointermove', e => { if (drag) dragApply(drag, dragValue(drag, e.clientX)); });
async function dragEnd(e, cancelled) {
  if (!drag) return;
  const d = drag; drag = null;
  d.m.classList.remove('dragging');
  try { d.m.releasePointerCapture(e.pointerId); } catch { /* ignore */ }
  if (cancelled || d.value === d.start) return render();
  await applyUsed(d.id, d.value, `已用额度改为 ${d.value}%`);
}
document.addEventListener('pointerup', e => dragEnd(e, false));
document.addEventListener('pointercancel', e => dragEnd(e, true));

// 时间线十字线：鼠标悬停显示该时刻
const tlHost = document.getElementById('timeline');
function hideXh() { const g = tlHost.querySelector('.xh-g'); if (g) g.style.display = 'none'; }
tlHost.addEventListener('mousemove', e => {
  const svg = tlHost.querySelector('.tl-inner > svg'); const g = tlHost.querySelector('.xh-g');
  if (!svg || !g || e.target.closest('.tl-labels') || e.target.closest('.tl-head')) return hideXh();
  const px = e.clientX - svg.getBoundingClientRect().left;
  if (px < 0 || px > TL.W) return hideXh();
  const t = new Date(TL.start.getTime() + px / TL.scale * D);
  t.setMinutes(Math.round(t.getMinutes() / 10) * 10, 0, 0);
  g.style.display = '';
  g.querySelector('line').setAttribute('x1', px); g.querySelector('line').setAttribute('x2', px);
  const chip = g.querySelector('.xh-chip'); const text = chip.querySelector('text');
  text.textContent = `${DAYS[(t.getDay() + 6) % 7]} ${fmtDate(t)} ${pad(t.getHours())}:${pad(t.getMinutes())}`;
  const w = Math.ceil(text.getBBox().width) + 12; chip.querySelector('rect').setAttribute('width', w);
  const cx = px + 8 + w > TL.W ? px - 8 - w : px + 8;
  chip.setAttribute('transform', `translate(${cx}, 23)`);
});
tlHost.addEventListener('mouseleave', hideXh);

document.getElementById('addBtn').addEventListener('click', () => openEditor(null));
document.getElementById('sort').addEventListener('change', e => { sortBy = e.target.value; savePrefs(); render(); });
document.getElementById('provFilter').addEventListener('change', e => { filterProvider = e.target.value; savePrefs(); render(); });
document.getElementById('ownerFilter').addEventListener('change', e => { filterOwner = e.target.value; savePrefs(); render(); });
function applyViewButtons() {
  document.querySelectorAll('#viewSwitch button').forEach(x => x.classList.toggle('active', x.dataset.view === view));
}
document.getElementById('viewSwitch').addEventListener('click', e => {
  const b = e.target.closest('button'); if (!b) return;
  view = b.dataset.view;
  applyViewButtons(); savePrefs();
  render();
});

// 深浅色切换（跟随系统，可手动覆盖并记住）
const themeBtn = document.getElementById('themeBtn');
const isDark = () => { const t = document.documentElement.dataset.theme; return t ? t === 'dark' : matchMedia('(prefers-color-scheme: dark)').matches; };
function applyTheme(t) { if (t) document.documentElement.dataset.theme = t; else delete document.documentElement.dataset.theme; themeBtn.innerHTML = icon(isDark() ? 'sun' : 'moon'); }
themeBtn.addEventListener('click', () => { const next = isDark() ? 'light' : 'dark'; try { localStorage.setItem('theme', next); } catch { /* 私密模式等 */ } applyTheme(next); });
let savedTheme = null; try { savedTheme = localStorage.getItem('theme'); } catch { /* ignore */ }
applyTheme(savedTheme);

load();
setInterval(() => { if (!document.hidden && !refreshing) load(); }, 60000);
window.addEventListener('pageshow', e => { if (e.persisted) location.reload(); });
document.addEventListener('visibilitychange', () => { if (!document.hidden) load(); });
