const API = '/api';

let AUTH = { token: null, role: null, name: null, user_id: null };
try {
  const saved = JSON.parse(localStorage.getItem('auth') || 'null');
  if (saved && saved.access_token) {
    AUTH.token = saved.access_token;
    AUTH.role = saved.role;
    AUTH.name = saved.full_name || saved.name || null;
    AUTH.user_id = saved.user_id || null;
  }
} catch {}

async function apiGet(path) {
  const headers = {};
  if (AUTH.token) headers['Authorization'] = `Bearer ${AUTH.token}`;
  const res = await fetch(`${API}${path}`, { headers });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

async function apiPost(path, body) {
  const headers = { 'Content-Type': 'application/json' };
  if (AUTH.token) headers['Authorization'] = `Bearer ${AUTH.token}`;
  const res = await fetch(`${API}${path}`, {
    method: 'POST',
    headers,
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

function byId(id) { return document.getElementById(id); }

// Users
const userForm = byId('userForm');
const usersList = byId('usersList');
byId('refreshUsers')?.addEventListener('click', () => {
  if (AUTH.role === 'admin' || AUTH.role === 'regulator') {
    loadUsers();
  } else {
    alert('Only admin or regulator can view users.');
  }
});
userForm?.addEventListener('submit', async (e) => {
  e.preventDefault();
  try {
    if (AUTH.role !== 'admin') { alert('Only admin can create users. Please login as Admin.'); return; }
    const payload = {
      email: byId('u_email').value,
      full_name: byId('u_name').value,
      role: byId('u_role').value,
      password: byId('u_password').value,
      public_key: byId('u_pubkey').value.trim(),
      status: 'active',
    };
    const user = await apiPost('/auth/admin/create-user', payload);
    alert(`User created id=${user.id}`);
    loadUsers();
  } catch (err) { alert(`Error: ${err.message}`); }
});
async function loadUsers() {
  try {
    const data = await apiGet('/users/');
    usersList.innerHTML = '';
    data.forEach(u => {
      const li = document.createElement('li');
      li.textContent = `#${u.id} ${u.full_name} <${u.email}> [${u.role}]`;
      usersList.appendChild(li);
    });
  } catch (err) { alert(`Error: ${err.message}`); }
}

// Transactions
const txForm = byId('txForm');
const txTableDiv = byId('txTable');
byId('refreshTx')?.addEventListener('click', loadTx);
txForm?.addEventListener('submit', async (e) => {
  e.preventDefault();
  try {
    const payload = {
      amount: parseFloat(byId('t_amount').value),
      from_account: byId('t_from').value,
      to_account: byId('t_to').value,
      description: byId('t_desc').value,
      timestamp: new Date().toISOString(),
    };
    const tx = await apiPost('/transactions/', payload);
    alert(`Transaction created id=${tx.id}, risk=${tx.risk_level} (score=${(tx.risk_score||0).toFixed(2)}), required signatures=${tx.required_signatures}`);
    loadTx();
  } catch (err) { alert(`Error: ${err.message}`); }
});
async function loadTx() {
  try {
    const rows = await apiGet('/transactions/');
    const html = [
      `<table><thead><tr><th>ID</th><th>Amount</th><th>From</th><th>To</th><th>Status</th><th>Risk</th><th>Required</th><th>Created</th><th>Actions</th></tr></thead><tbody>`
    ];
    rows.forEach(t => {
      const approveHref = `/approvals.html?tx=${t.id}`;
      html.push(
        `<tr>`+
        `<td>${t.id}</td>`+
        `<td>${t.amount}</td>`+
        `<td>${t.from_account}</td>`+
        `<td>${t.to_account}</td>`+
        `<td>${t.status}</td>`+
        `<td>${t.risk_level} (${(t.risk_score||0).toFixed(2)})</td>`+
        `<td>${t.required_signatures}</td>`+
        `<td>${new Date(t.created_at).toLocaleString()}</td>`+
        `<td><a class="button" href="${approveHref}">Approve</a></td>`+
        `</tr>`
      );
    });
    html.push('</tbody></table>');
    txTableDiv.innerHTML = html.join('');
  } catch (err) { alert(`Error: ${err.message}`); }
}

// Signatures
const signForm = byId('signForm');
const s_ts = byId('s_ts') || { value: '' };
const s_msg = byId('s_msg') || { value: '' };
async function updateSignMessagePreview() {
  const txid = byId('s_txid')?.value;
  const signer = byId('s_signer')?.value;
  const nowIso = new Date().toISOString();
  if (byId('s_ts')) byId('s_ts').value = nowIso;
  try {
    if (!txid) { s_msg.value = ''; return; }
    // Fetch the transaction to build the canonical message with real fields
    const tx = await apiGet(`/transactions/${txid}`);
    const amt = (tx && tx.amount != null) ? tx.amount : '?';
    const from = (tx && tx.from_account) || '?';
    const to = (tx && tx.to_account) || '?';
    const desc = (tx && (tx.description||'')) || '?';
    const msg = `tx_id=${txid}|amount=${amt}|from=${from}|to=${to}|desc=${desc}|signer=${signer||'?'}|sig_ts=${nowIso}`;
    if (s_msg.tagName === 'TEXTAREA') s_msg.value = msg; else s_msg.textContent = msg;
  } catch (e) {
    // Fallback to template if fetch fails
    const fallback = `tx_id=${txid}|amount=?|from=?|to=?|desc=?|signer=${signer||'?'}|sig_ts=${nowIso}`;
    if (s_msg.tagName === 'TEXTAREA') s_msg.value = fallback; else s_msg.textContent = fallback;
  }
}
['s_txid','s_signer'].forEach(id => byId(id)?.addEventListener('input', () => { updateSignMessagePreview(); }));
if (byId('s_txid') && byId('s_signer')) updateSignMessagePreview();

// Prefill approvals form from query parameter (?tx=123)
(function prefillApprovalsFromQuery(){
  try {
    const params = new URLSearchParams(window.location.search || '');
    const tx = params.get('tx');
    if (tx && byId('s_txid')) {
      byId('s_txid').value = tx;
      if (typeof updateSignMessagePreview === 'function') updateSignMessagePreview();
    }
    // If signer is blank, prefill from saved auth
    if (byId('s_signer')) {
      if (AUTH.user_id) {
        byId('s_signer').value = AUTH.user_id;
        byId('s_signer').readOnly = true;
        byId('s_signer').title = 'Signer is locked to the currently logged-in user.';
      }
      if (typeof updateSignMessagePreview === 'function') updateSignMessagePreview();
    }
  } catch (e) {}
})();

// Optional simulate button on Approvals page (if present)
byId('btnSim')?.addEventListener('click', async () => {
  try {
    const msg = (byId('s_msg')?.value || byId('s_msg')?.textContent || '').toString();
    if (!msg) { alert('Message is empty. Enter tx id and signer first.'); return; }
    // Simple SHA-256 base64 using Web Crypto API
    const enc = new TextEncoder();
    const data = enc.encode(msg);
    const digest = await crypto.subtle.digest('SHA-256', data);
    const bytes = new Uint8Array(digest);
    let binary = '';
    for (let i=0;i<bytes.length;i++) binary += String.fromCharCode(bytes[i]);
    const b64 = btoa(binary);
    byId('s_sig').value = b64;
  } catch (e) { alert('Simulate error: ' + e.message); }
});

signForm?.addEventListener('submit', async (e) => {
  e.preventDefault();
  const btn = signForm.querySelector('button[type="submit"]');
  const statusEl = byId('s_status');
  try {
    const txid = parseInt(byId('s_txid').value, 10);
    // Force signer to current authenticated user to satisfy backend checks
    const signerId = AUTH.user_id ? parseInt(AUTH.user_id, 10) : parseInt(byId('s_signer').value, 10);
    const signature = byId('s_sig').value.trim();
    if (!txid || !signerId || !signature) {
      alert('Please enter Transaction ID, Signer ID, and Signature.');
      if (statusEl) { statusEl.textContent = 'Please enter Transaction ID, Signer ID, and Signature.'; statusEl.style.color = '#f44336'; }
      return;
    }
    // Basic base64 validation
    try { atob(signature); } catch { alert('Signature must be base64.'); return; }
    if (btn) { btn.disabled = true; btn.textContent = 'Submitting...'; }
    if (statusEl) { statusEl.textContent = 'Submitting signature...'; statusEl.style.color = '#90a4ae'; statusEl.scrollIntoView({ behavior: 'smooth', block: 'nearest' }); }
    // Ensure timestamp is fresh
    if (byId('s_ts')) byId('s_ts').value = new Date().toISOString();
    const payload = { signer_id: signerId, signature, timestamp: byId('s_ts') ? byId('s_ts').value : new Date().toISOString() };
    const resp = await apiPost(`/transactions/${txid}/sign`, payload);
    const role = (AUTH.role||'').toLowerCase();
    const nextUrl = role === 'teller' ? (`/manager.html?tx=${encodeURIComponent(txid)}`) : (role === 'manager' ? (`/auditor.html?tx=${encodeURIComponent(txid)}`) : null);
    const successMsg = `Signature recorded id=${resp.id || ''}${nextUrl ? ' — redirecting...' : ''}`;
    alert(successMsg);
    if (statusEl) { statusEl.textContent = successMsg; statusEl.style.color = '#4caf50'; }
    // Auto-refresh audit on this page if present
    if (byId('a_txid')) {
      byId('a_txid').value = String(txid);
      byId('loadAudit')?.click();
    }
    // Optionally route back to role dashboard for smooth workflow after short delay
    if (nextUrl) setTimeout(() => { window.location.href = nextUrl; }, 900);
  } catch (err) {
    let msg = `Error: ${err.message || err}`;
    if ((err.message || '').includes('Forbidden')) {
      msg = 'Forbidden: You must be logged in as the authorized signer (Teller/Manager) for this transaction. Please logout and login with the correct account.';
    }
    alert(msg);
    if (statusEl) { statusEl.textContent = msg; statusEl.style.color = '#f44336'; }
  } finally {
    if (btn) { btn.disabled = false; btn.textContent = 'Submit Signature'; }
  }
});

// Audit
const auditList = byId('auditList');
byId('loadAudit')?.addEventListener('click', async () => {
  try {
    const txid = parseInt(byId('a_txid').value, 10);
    const rows = await apiGet(`/audit/${txid}`);
    auditList.innerHTML = '';
    rows.forEach(r => {
      const li = document.createElement('li');
      li.innerHTML = `<div><strong>${r.action}</strong> at ${new Date(r.created_at).toLocaleString()}</div>
        <div>prev=${r.prev_hash.slice(0,12)}..., curr=${r.curr_hash.slice(0,12)}..., payload=${r.payload_hash.slice(0,12)}...</div>`;
      auditList.appendChild(li);
    });
  } catch (err) { alert(`Error: ${err.message}`); }
});

// Quantum
byId('runShor')?.addEventListener('click', async () => {
  try {
    const n = parseInt(byId('q_n').value, 10);
    const out = await apiGet(`/quantum/shor?n=${n}`);
    byId('q_out').textContent = JSON.stringify(out, null, 2);
  } catch (err) { byId('q_out').textContent = `Error: ${err.message}`; }
});

// initial loads (guarded)
if (AUTH.role === 'admin' || AUTH.role === 'regulator') {
  loadUsers();
}
if (byId('txTable')) loadTx();

// Blockchain: MetaMask connect and node/contract info
async function loadChainInfo() {
  try {
    const info = await apiGet('/blockchain/info');
    byId('chainInfo').textContent = JSON.stringify(info, null, 2);
  } catch (e) {
    byId('chainInfo').textContent = 'Unable to connect to Ganache backend.';
  }
  try {
    const meta = await apiGet('/blockchain/meta');
    byId('contractMeta').textContent = JSON.stringify(meta, null, 2);
  } catch (e) {
    byId('contractMeta').textContent = 'No contract metadata available.';
  }
}

async function connectMetaMask() {
  if (!window.ethereum) {
    alert('MetaMask not detected. Please install MetaMask.');
    return;
  }
  try {
    const accounts = await window.ethereum.request({ method: 'eth_requestAccounts' });
    const chainId = await window.ethereum.request({ method: 'eth_chainId' });
    byId('mmAccount').value = accounts[0] || '';
    byId('mmChain').value = chainId;
  } catch (e) {
    alert('MetaMask connection failed: ' + e.message);
  }
}

const mmBtn = byId('mmConnect');
if (mmBtn) mmBtn.addEventListener('click', connectMetaMask);
loadChainInfo();

// ===== Auth (Register/Login/Logout) =====
const loginForm = byId('loginForm');
const logoutBtn = byId('logoutBtn');
const loginInfo = byId('loginInfo');
const registerForm = byId('registerForm');
const authRoleSel = byId('auth_role');
const loginHeader = byId('loginHeader');
const registerHeader = byId('registerHeader');
const navLogout = byId('navLogout');

function toggleAuthForms() {
  if (!authRoleSel) return;
  const role = authRoleSel.value;
  // Sender: show register + login; Others: login only
  if (loginHeader) loginHeader.style.display = 'block';
  if (loginForm) loginForm.style.display = 'block';
  const showRegister = role === 'sender';
  if (registerHeader) registerHeader.style.display = showRegister ? 'block' : 'none';
  if (registerForm) registerForm.style.display = showRegister ? 'block' : 'none';
}
authRoleSel?.addEventListener('change', toggleAuthForms);
toggleAuthForms();

function updateAuthUI() {
  if (loginInfo) {
    if (AUTH.token) {
      loginInfo.textContent = `Logged in as ${AUTH.name || ''} [${AUTH.role}]`;
    } else {
      loginInfo.textContent = 'Not logged in';
    }
  }
  if (navLogout) {
    navLogout.style.display = AUTH.token ? 'inline-block' : 'none';
  }
  applyRoleGuards();
  // Auto-load users for admin/regulator; clear otherwise
  if (AUTH.role === 'admin' || AUTH.role === 'regulator') {
    loadUsers();
    if (typeof loadSystemHealth === 'function') loadSystemHealth();
  } else if (usersList) {
    usersList.innerHTML = '';
  }
  // Load role-specific pending queues
  if (AUTH.role === 'teller' && typeof loadPendingFor === 'function') {
    loadPendingFor('teller');
  }
  if (AUTH.role === 'manager' && typeof loadPendingFor === 'function') {
    loadPendingFor('manager');
  }
}

loginForm?.addEventListener('submit', async (e) => {
  e.preventDefault();
  try {
    const data = await apiPost('/auth/login', {
      email: byId('l_email').value,
      password: byId('l_password').value,
    });
    AUTH.token = data.access_token;
    AUTH.role = data.role;
    AUTH.name = data.full_name;
    AUTH.user_id = data.user_id;
    localStorage.setItem('auth', JSON.stringify(data));
    updateAuthUI();
    alert('Login successful.');
    const role = (data.role || '').toLowerCase();
    const redirects = {
      sender: '/sender.html',
      teller: '/teller.html',
      manager: '/manager.html',
      admin: '/admin.html',
      auditor: '/auditor.html',
      regulator: '/regulator.html',
    };
    if (redirects[role]) {
      window.location.href = redirects[role];
    }
  } catch (err) { alert(`Login error: ${err.message}`); }
});

// ===== Metrics and Charts =====
async function loadRiskMetrics() {
  try {
    const data = await apiGet('/transactions/metrics/risk-distribution');
    renderRiskChart(data);
  } catch (e) {}
}

async function loadFeatureImportance() {
  try {
    const data = await apiGet('/transactions/metrics/feature-importance');
    renderFeatureChart(data.features || []);
  } catch (e) {}
}

function renderRiskChart({ low = 0, high = 0 }) {
  const el = byId('graphRisk');
  if (!el) return;
  const max = Math.max(low, high, 1);
  el.innerHTML = '';
  const makeBar = (label, value, color) => {
    const wrap = document.createElement('div');
    wrap.style.display = 'inline-block';
    wrap.style.width = '80px';
    wrap.style.marginRight = '12px';
    const bar = document.createElement('div');
    bar.style.background = color;
    bar.style.height = Math.round((value / max) * 120) + 'px';
    bar.style.width = '100%';
    const cap = document.createElement('div');
    cap.style.textAlign = 'center';
    cap.style.marginTop = '4px';
    cap.innerHTML = `${label}<br><small>${value}</small>`;
    wrap.appendChild(bar);
    wrap.appendChild(cap);
    return wrap;
  };
  el.appendChild(makeBar('Low', low, '#4caf50'));
  el.appendChild(makeBar('High', high, '#f44336'));
}

function renderFeatureChart(features) {
  const el = byId('graphFeat');
  if (!el) return;
  el.innerHTML = '';
  const max = Math.max(...features.map(f => f.importance || 0), 1);
  features.forEach(f => {
    const row = document.createElement('div');
    row.style.display = 'flex';
    row.style.alignItems = 'center';
    row.style.margin = '6px 0';
    const label = document.createElement('div');
    label.style.width = '120px';
    label.textContent = f.name;
    const bar = document.createElement('div');
    bar.style.height = '18px';
    bar.style.background = '#2196f3';
    bar.style.width = Math.round((f.importance / max) * 240) + 'px';
    bar.style.marginLeft = '8px';
    const val = document.createElement('div');
    val.style.marginLeft = '8px';
    val.textContent = (f.importance || 0).toFixed(3);
    row.appendChild(label);
    row.appendChild(bar);
    row.appendChild(val);
    el.appendChild(row);
  });
}

loadRiskMetrics();
loadFeatureImportance();

// ===== System Health (Admin) =====
async function loadSystemHealth() {
  try {
    const data = await apiGet('/dashboards/system/health');
    const el = byId('systemHealth');
    if (el) el.textContent = JSON.stringify(data, null, 2);
  } catch (e) {
    const el = byId('systemHealth');
    if (el) el.textContent = 'Unable to load system health';
  }
}

// ===== Auditor Export =====
byId('ax_export')?.addEventListener('click', async () => {
  try {
    const txid = parseInt(byId('ax_txid').value, 10);
    if (!txid) { alert('Enter a transaction ID'); return; }
    const headers = {};
    if (AUTH.token) headers['Authorization'] = `Bearer ${AUTH.token}`;
    const res = await fetch(`${API}/audit/export/${txid}`, { headers });
    if (!res.ok) throw new Error(await res.text());
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `audit_tx_${txid}.csv`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  } catch (e) { alert(`Export error: ${e.message}`); }
});

// ===== Pending Queues for Teller/Manager =====
async function loadPendingFor(role) {
  try {
    const path = role === 'manager' ? '/transactions/pending/manager' : '/transactions/pending/teller';
    const rows = await apiGet(path);
    const containerId = role === 'manager' ? 'dash_manager' : 'dash_teller';
    const container = byId(containerId);
    if (!container) return;
    let list = container.querySelector('.pendingList');
    if (!list) {
      const title = document.createElement('h4');
      title.textContent = 'Pending Transactions';
      list = document.createElement('div');
      list.className = 'pendingList';
      container.appendChild(title);
      container.appendChild(list);
    }
    const html = [`<table><thead><tr><th>ID</th><th>Amount</th><th>From</th><th>To</th><th>Risk</th><th>Required</th></tr></thead><tbody>`];
    rows.forEach(t => {
      html.push(`<tr><td>${t.id}</td><td>${t.amount}</td><td>${t.from_account}</td><td>${t.to_account}</td><td>${t.risk_level} (${(t.risk_score||0).toFixed(2)})</td><td>${t.required_signatures}</td></tr>`);
    });
    html.push('</tbody></table>');
    list.innerHTML = html.join('');
  } catch (e) {}
}

async function doLogout() {
  try { await apiPost('/auth/logout', {}); } catch {}
  AUTH = { token: null, role: null, name: null };
  localStorage.removeItem('auth');
  updateAuthUI();
}
logoutBtn?.addEventListener('click', doLogout);
navLogout?.addEventListener('click', (e) => { e.preventDefault(); doLogout(); });

registerForm?.addEventListener('submit', async (e) => {
  e.preventDefault();
  try {
    const payload = {
      email: byId('r_email').value,
      full_name: byId('r_name').value,
      role: 'sender',
      password: byId('r_password').value,
    };
    const res = await apiPost('/auth/register', payload);
    alert('Registered successfully. You can now log in.');
  } catch (err) { alert(`Register error: ${err.message}`); }
});

// Admin create user
const adminForm = byId('adminCreateForm');
adminForm?.addEventListener('submit', async (e) => {
  e.preventDefault();
  try {
    if (AUTH.role !== 'admin') { alert('Admin only.'); return; }
    const payload = {
      email: byId('a_email').value,
      full_name: byId('a_name').value,
      role: byId('a_role').value,
      password: byId('a_password').value,
      status: byId('a_status').value,
    };
    const res = await apiPost('/auth/admin/create-user', payload);
    alert(`User created id=${res.id}`);
  } catch (err) { alert(`Admin create error: ${err.message}`); }
});

// ===== Frontend Route Guards for Dashboards =====
const dashIds = ['sender','receiver','teller','manager','auditor','admin','regulator'];
function applyRoleGuards() {
  const warn = byId('roleWarn');
  dashIds.forEach(r => {
    const el = byId(`dash_${r}`);
    if (!el) return;
    if (!AUTH.role) {
      el.style.display = 'none';
    } else if (AUTH.role === r) {
      el.style.display = 'block';
    } else if (AUTH.role === 'admin' && r === 'admin') {
      el.style.display = 'block';
    } else {
      el.style.display = 'none';
    }
  });
  warn.textContent = AUTH.role ? `Visible: ${AUTH.role} dashboard` : 'Login to view your role dashboard';
  // Section-level guards
  const txSection = byId('transactions');
  if (txSection) txSection.style.display = (AUTH.role === 'sender') ? 'block' : 'none';
  const appr = byId('approvals');
  if (appr) appr.style.display = (AUTH.role === 'teller' || AUTH.role === 'manager') ? 'block' : 'none';
  const usersSection = byId('users');
  if (usersSection) usersSection.style.display = (AUTH.role === 'admin' || AUTH.role === 'regulator') ? 'block' : 'none';
}

updateAuthUI();
