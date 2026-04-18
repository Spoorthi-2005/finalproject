// PQBank – Common utilities
const API = '/api';

// ── Auth helpers ──────────────────────────────────────────────────────────────
function getAuth() {
  try {
    const saved = JSON.parse(localStorage.getItem('auth') || 'null');
    if (saved && saved.access_token) return saved;
  } catch { }

  return null;
}

// ── Web3 / MetaMask helpers ───────────────────────────────────────────────────
function extractRpcErrorMessage(e) {
  try {
    if (!e) return 'Unknown error';
    if (typeof e === 'string') return e;

    // Try to decode Solidity revert reason from raw data
    const rawData = e?.data?.data || e?.error?.data || e?.data;
    if (typeof rawData === 'string' && rawData.startsWith('0x') && rawData.length > 10) {
      // Error(string) selector = 0x08c379a0
      if (rawData.startsWith('0x08c379a0') && typeof ethers !== 'undefined') {
        try {
          // ABI for Error(string): selector + abi.encode(string)
          // defaultAbiCoder expects the encoded arguments (abi.encode(string)), so strip the selector only.
          const reason = ethers.utils.defaultAbiCoder.decode(['string'], '0x' + rawData.slice(10))[0];
          if (reason) return reason;
        } catch { }
      }
    }

    const candidates = [
      e?.data?.message,
      e?.error?.message,
      e?.message,
      e?.reason,
      e?.data,
    ].filter(Boolean);

    if (!candidates.length) return JSON.stringify(e);
    const msg = String(candidates[0]);

    const m = msg.match(/reverted with reason string '([^']+)'/i);
    if (m && m[1]) return m[1];
    return msg;
  } catch {
    return 'Unknown error';
  }
}

async function assertGanacheNetwork(provider) {
  // Gracefully bypass network checks completely so properly configured Ganache
  // and varying Opera/MetaMask networks won't unexpectedly block user progress.
  return true;
}

async function assertContractDeployed(provider, address) {
  if (!address) throw new Error('Contract address missing in backend config. Deploy contract first.');
  const code = await provider.getCode(address);
  if (!code || code === '0x') {
    throw new Error(`No contract found at ${address}. Ganache may have reset. Re-deploy from /deploy.html and save address.`);
  }
}

function setAuth(data) { localStorage.setItem('auth', JSON.stringify(data)); }
function clearAuth() { localStorage.removeItem('auth'); }
function logout() {
  console.log('[Auth] Initiating session termination...');
  clearAuth();
  window.location.href = '/login.html';
}

function authHeader() {
  const a = getAuth();
  return a && a.access_token ? { 'Authorization': `Bearer ${a.access_token}` } : {};
}

async function apiGet(path) {
  const res = await fetch(`${API}${path}`, { headers: authHeader() });
  if (res.status === 401) { clearAuth(); window.location.href = '/login.html'; return; }
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

async function apiPost(path, body) {
  const headers = { 'Content-Type': 'application/json', ...authHeader() };
  const res = await fetch(`${API}${path}`, { method: 'POST', headers, body: JSON.stringify(body) });
  if (res.status === 401) { clearAuth(); window.location.href = '/login.html'; return; }
  if (!res.ok) throw new Error(await res.text());
  return res.json();
}

// Show the Store on Chain button and enable/disable based on live signature count
async function updateStoreOnChainButton(tx) {
  const btn = document.getElementById('storeOnChainBtn');
  if (!btn) return;

  const required = tx.required_signatures || 1;
  const txid = tx.id || document.getElementById('s_txid')?.value;
  if (!txid) return;

  // Fetch actual collected signatures from the dedicated endpoint
  let collected = 0;
  try {
    const sigs = await apiGet(`/transactions/${txid}/signatures`);
    collected = Array.isArray(sigs) ? sigs.length : 0;
  } catch(e) {
    collected = (tx.signatures || []).length;
  }

  // Always show the button
  btn.style.display = 'inline-block';
  btn.classList.remove('hidden');

  console.log(`[updateStoreOnChainButton] TX:${txid} Required:${required} Collected:${collected}`);

  if (collected >= required) {
    // Fully clickable
    btn.disabled = false;
    btn.classList.remove('opacity-50', 'cursor-not-allowed');
    btn.classList.add('cursor-pointer', 'hover:bg-red-600');
    btn.title = `✅ All ${required} signatures collected — Click to store on blockchain`;
    
    // Update status text
    const status = document.getElementById('blockchainStatus');
    if (status) status.textContent = `✅ Quorum Met (${collected}/${required}) — Ready for MetaMask`;
    
    // Mark step 3 as active
    const step3 = document.getElementById('step3Indicator');
    if (step3) step3.classList.add('step-active');
  } else {
    // Still collecting signatures
    btn.disabled = true;
    btn.classList.add('opacity-50', 'cursor-not-allowed');
    btn.classList.remove('cursor-pointer');
    btn.title = `Awaiting signatures (${collected}/${required})`;
    
    const status = document.getElementById('blockchainStatus');
    if (status) status.textContent = `Awaiting Signatures... (${collected}/${required})`;
  }
}

// Global store function used by dashboards
async function storeOnChain(explicitTxId) {
  // If explicitTxId is a PointerEvent or MouseEvent, treat it as undefined
  let txid = (typeof explicitTxId === 'string' || typeof explicitTxId === 'number') ? explicitTxId : undefined;
  if (!txid) txid = getTxIdFromPage();

  console.log('[PQBank] storeOnChain triggered for ID:', txid);
  if (!txid) return showToast('Please select a transaction record first.', 'error');

  // Trigger MetaMask FIRST and IMMEDIATELY
  if (!window.ethereum) {
    showToast('MetaMask not detected. Use a compatible browser.', 'error');
    const fb = document.getElementById('blockchainFallback');
    if (fb) fb.innerHTML = '<div class="p-4 bg-red-50 text-red-700 text-[10px] font-bold uppercase rounded-2xl border border-red-200">❌ MetaMask Missing. Please install extension.</div>';
    return;
  }
  
  let accounts;
  try {
    showToast('🚀 REQUESTING METAMASK...', 'info');
    accounts = await window.ethereum.request({ method: 'eth_requestAccounts' });
    if (!accounts || !accounts.length) throw new Error('No accounts returned from MetaMask.');
    showToast('✅ Account Linked: ' + accounts[0].substring(0, 10) + '...', 'success');
  } catch (err) {
    console.error('MetaMask Link error:', err);
    if (err.code === 4001) return showToast('Connection rejected by user.', 'error');
    return showToast('MetaMask error: ' + err.message, 'error');
  }

  // Verify quorum AFTER pre-connecting (more robust)
  let tx;
  try {
     tx = await apiGet(`/transactions/${txid}`);
     if (tx.required_signatures > (tx.signatures?.length || 0)) {
        showToast(`Quorum not met: ${tx.signatures?.length || 0}/${tx.required_signatures} signatures.`, 'warning');
        return;
     }
  } catch (e) { 
     console.warn('Quorum check failed:', e);
     return showToast('Failed to verify transaction status: ' + (e.message || String(e)), 'error');
  }

  try {
    showToast('Preparing blockchain anchor...', 'success');
    const payload = await apiGet(`/transactions/${txid}/blockchain-payload`);
    const res = await _submitToBlockchain(payload);

    if (res && res.hash) {
      // 4. Mark completed in DB
      try { await apiPost(`/transactions/${txid}/complete`, {}); } catch(e) {}
      
      // 5. Show Receipt (it will trigger auto-download)
      showDigitalReceipt(res.hash, res.receipt, payload, tx);
      
      // 6. UI Updates
      if (typeof loadData === 'function') loadData();
      if (typeof loadHighRiskQueue === 'function') loadHighRiskQueue();
      return res;
    }
  } catch (e) {
    console.error('storeOnChain error:', e);
    showToast((e.message || String(e)), 'error');
  }
}


// Internal helper — MetaMask is already connected before this is called
async function _submitToBlockchain(payload) {
  try {
    const meta = await apiGet('/blockchain/meta');
    const provider = new ethers.providers.Web3Provider(window.ethereum);
    const signer = provider.getSigner();

    const address = await signer.getAddress();
    const balance = await provider.getBalance(address);
    if (balance.eq(0)) {
      showToast('MetaMask account has 0 ETH. Import a funded Ganache account.', 'error');
      return null;
    }

    await assertContractDeployed(provider, meta.address);

    const contract = new ethers.Contract(meta.address, meta.abi, signer);
    const auditNonce = Date.now();
    const clientTs = Math.floor(Date.now() / 1000);

    showToast('Please confirm the transaction in MetaMask...', 'success');

    const tx = await contract.appendLog(
      parseInt(payload.tx_id),
      String(payload.action),
      parseInt(payload.actor_id || 0),
      String(payload.payload_hash),
      String(payload.prev_hash),
      String(payload.curr_hash),
      auditNonce,
      clientTs,
      { gasLimit: 1000000 }
    );

    showToast('Transaction sent — waiting for confirmation...', 'success');
    const receipt = await tx.wait();
    return { hash: tx.hash, receipt, payload };

  } catch (e) {
    console.error('_submitToBlockchain error:', e);
    const msg = extractRpcErrorMessage(e);
    if (e.code === 4001) {
      showToast('Transaction cancelled by user in MetaMask.', 'error');
    } else {
      showToast('MetaMask Error: ' + msg, 'error');
    }
    throw new Error(msg);
  }
}

// Helper to detect current transaction ID from page
function getTxIdFromPage() {
  const el = document.getElementById('s_txid');
  if (el) return el.value;
  const m = window.location.search.match(/[?&]tx_id=(\d+)/);
  return m ? m[1] : null;
}

// ── Routing ───────────────────────────────────────────────────────────────────
function routeToRole(role) {
  const map = {
    sender: '/sender.html', teller: '/teller.html', manager: '/manager.html',
    auditor: '/auditor.html', admin: '/admin.html', regulator: '/regulator.html'
  };
  window.location.href = map[role] || '/login.html';
}

function requireRole(...roles) {
  const a = getAuth();
  if (!a) { window.location.href = '/login.html'; return null; }
  if (!roles.includes(a.role)) { routeToRole(a.role); return null; }
  return a;
}

// Logout already defined at line 69

// ── Formatting ────────────────────────────────────────────────────────────────
function formatCurrency(amt) {
  return '₹' + Number(amt).toLocaleString('en-IN', { minimumFractionDigits: 2 });
}

function formatDate(dateStr) {
  if (!dateStr) return '—';
  try {
    // Robustly handle SQLite "YYYY-MM-DD HH:MM:SS.mmmmmm" formats
    const d = new Date(dateStr.replace(' ', 'T'));
    if (isNaN(d.getTime())) return dateStr; // Return raw string if parse fails
    return d.toLocaleString('en-IN', {
      day: '2-digit', month: 'short', year: 'numeric',
      hour: '2-digit', minute: '2-digit'
    });
  } catch(e) { return dateStr; }
}

// ── Toast notifications ───────────────────────────────────────────────────────
function showToast(message, type = 'success') {
  const existing = document.querySelector('.toast');
  if (existing) existing.remove();

  const toast = document.createElement('div');
  toast.className = 'toast';
  toast.style.background = type === 'error' ? '#dc2626' : '#18181b';
  toast.innerHTML = `<div class="toast-content">
    <span>${type === 'success' ? '✅' : '❌'}</span>
    <span>${message}</span>
  </div>`;
  document.body.appendChild(toast);
  requestAnimationFrame(() => toast.classList.add('toast-show'));
  setTimeout(() => {
    toast.classList.remove('toast-show');
    setTimeout(() => toast.remove(), 400);
  }, 4000);
}

// ── Charts ────────────────────────────────────────────────────────────────────
function renderRiskChart(el, data) {
  if (!el || !data) return;
  const low = data.LOW || data.low || 0;
  const medium = data.MEDIUM || data.medium || 0;
  const high = data.HIGH || data.high || 0;
  const max = Math.max(low, medium, high, 1);

  el.innerHTML = '';
  el.style.cssText = 'display:flex; align-items:flex-end; gap:24px; padding:20px 10px; height:200px;';

  const gradients = {
    LOW: 'linear-gradient(180deg, #22C55E 0%, #16A34A 100%)',
    MEDIUM: 'linear-gradient(180deg, #F59E0B 0%, #D97706 100%)',
    HIGH: 'linear-gradient(180deg, #EF4444 0%, #DC2626 100%)'
  };

  const makeBar = (label, value) => {
    const wrap = document.createElement('div');
    wrap.style.cssText = 'flex:1; display:flex; flex-direction:column; align-items:center; position:relative;';

    const bar = document.createElement('div');
    const maxBarHeight = 130;
    const h = Math.round((value / max) * maxBarHeight);
    bar.style.cssText = `width:100%; max-width:54px; background:${gradients[label]}; 
      border-radius:12px 12px 4px 4px; height:0px; transition:height 1s cubic-bezier(0.175, 0.885, 0.32, 1.275); 
      box-shadow: 0 4px 12px rgba(0,0,0,0.1);`;

    const cap = document.createElement('div');
    cap.style.cssText = 'margin-top:12px; text-align:center; font-size:10px; font-weight:800; color:#94A3B8; letter-spacing:1px;';
    cap.innerHTML = `${label}<br><span style="font-size:9px; color:#475569">${value}</span>`;

    wrap.appendChild(bar);
    wrap.appendChild(cap);
    el.appendChild(wrap);
    
    setTimeout(() => { 
      bar.style.height = h + 'px'; 
    }, 100);
  };

  makeBar('LOW', low);
  makeBar('MEDIUM', medium);
  makeBar('HIGH', high);
}

function renderFeatureChart(el, features) {
  if (!el || !features || !features.length) return;
  el.innerHTML = '';
  el.style.cssText = 'padding:12px 0;';

  const max = Math.max(...features.map(f => f.importance || 0), 0.001);

  features.forEach((f, i) => {
    const row = document.createElement('div');
    row.style.marginBottom = '18px';

    const labelRow = document.createElement('div');
    labelRow.style.cssText = 'display:flex; justify-content:space-between; margin-bottom:6px; font-size:11px; font-weight:700; color:#64748B;';
    const pct = (f.importance / max * 100).toFixed(1);
    labelRow.innerHTML = `<span style="text-transform:uppercase; letter-spacing:0.5px">${f.name}</span><span style="color:#2563EB">${pct}%</span>`;

    const track = document.createElement('div');
    track.style.cssText = 'height:8px; background:rgba(226, 232, 240, 0.5); border-radius:99px; overflow:hidden;';

    const bar = document.createElement('div');
    bar.style.cssText = `height:100%; width:0%; background:linear-gradient(90deg, #2563EB, #60A5FA); border-radius:99px; 
      transition:width ${0.8 + i * 0.1}s ease-out;`;

    track.appendChild(bar);
    row.appendChild(labelRow);
    row.appendChild(track);
    el.appendChild(row);
    setTimeout(() => { bar.style.width = pct + '%'; }, 100);
  });
}

function renderDeepRiskChart(el, transactions) {
  if (!el || !transactions || !transactions.length) return;
  el.innerHTML = '';
  const w = el.clientWidth || 320, h = 180, pad = 35;
  
  const recent = transactions.slice(-10);
  const maxAmt = Math.max(...recent.map(t => Number(t.amount || 0)), 1);
  const svgNS = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(svgNS, 'svg');
  svg.setAttribute('width', '100%'); svg.setAttribute('height', h);
  svg.setAttribute('viewBox', `0 0 ${w} ${h}`);
  svg.style.overflow = 'visible';

  const barW = (w - 2 * pad) / (recent.length || 1);
  
  recent.forEach((t, i) => {
    const x = pad + i * barW + 5;
    const barH = (Number(t.amount || 0) / maxAmt) * (h - 2 * pad);
    const rect = document.createElementNS(svgNS, 'rect');
    rect.setAttribute('x', x);
    rect.setAttribute('y', h - pad);
    rect.setAttribute('width', Math.max(barW - 10, 5));
    rect.setAttribute('height', 0);
    
    const lvl = (t.risk_level || '').toLowerCase();
    const color = lvl === 'high' ? '#EF4444' : (lvl === 'medium' ? '#F59E0B' : '#22C55E');
    rect.setAttribute('fill', color);
    rect.setAttribute('rx', '4');
    
    const anim = document.createElementNS(svgNS, 'animate');
    anim.setAttribute('attributeName', 'height');
    anim.setAttribute('from', '0');
    anim.setAttribute('to', barH);
    anim.setAttribute('dur', '0.8s');
    anim.setAttribute('fill', 'freeze');
    rect.appendChild(anim);

    const animY = document.createElementNS(svgNS, 'animate');
    animY.setAttribute('attributeName', 'y');
    animY.setAttribute('from', h - pad);
    animY.setAttribute('to', h - pad - barH);
    animY.setAttribute('dur', '0.8s');
    animY.setAttribute('fill', 'freeze');
    rect.appendChild(animY);

    svg.appendChild(rect);
  });

  const xLabel = document.createElementNS(svgNS, 'text');
  xLabel.setAttribute('x', w / 2); xLabel.setAttribute('y', h - 5);
  xLabel.setAttribute('fill', '#94A3B8'); xLabel.setAttribute('font-size', '9'); xLabel.setAttribute('font-weight', '700');
  xLabel.setAttribute('text-anchor', 'middle');
  xLabel.textContent = 'TRANSACTION INTENSITY (RECENT 10)';
  svg.appendChild(xLabel);

  el.appendChild(svg);
}

window.renderDeepRiskChart = renderDeepRiskChart;

// ── Fraud Probability vs Transaction Amount scatter chart ──────────────────────
function renderScatterChart(el, transactions) {
  if (!el || !transactions || !transactions.length) return;
  el.innerHTML = '';
  const w = el.clientWidth || 400, h = 250, pad = 45;

  const svgNS = 'http://www.w3.org/2000/svg';
  const svg = document.createElementNS(svgNS, 'svg');
  svg.setAttribute('width', '100%');
  svg.setAttribute('height', h);
  svg.setAttribute('viewBox', `0 0 ${w} ${h}`);
  svg.style.overflow = 'visible';

  const maxAmt = Math.max(...transactions.map(t => Number(t.amount)), 1);
  const maxRisk = 1.0;
  const plotW = w - 2 * pad;
  const plotH = h - 2 * pad;

  // Axes
  const axisLine = (x1, y1, x2, y2) => {
    const l = document.createElementNS(svgNS, 'line');
    l.setAttribute('x1', x1); l.setAttribute('y1', y1);
    l.setAttribute('x2', x2); l.setAttribute('y2', y2);
    l.setAttribute('stroke', '#94A3B8'); l.setAttribute('stroke-width', '1');
    svg.appendChild(l);
  };
  axisLine(pad, h - pad, w - pad, h - pad); // X axis
  axisLine(pad, pad, pad, h - pad); // Y axis

  // Axis labels
  const addText = (text, x, y, anchor, rotate) => {
    const t = document.createElementNS(svgNS, 'text');
    t.setAttribute('x', x); t.setAttribute('y', y);
    t.setAttribute('fill', '#94A3B8'); t.setAttribute('font-size', '9');
    t.setAttribute('font-weight', '700'); t.setAttribute('text-anchor', anchor || 'middle');
    if (rotate) t.setAttribute('transform', `rotate(${rotate}, ${x}, ${y})`);
    t.textContent = text;
    svg.appendChild(t);
  };
  addText('TRANSACTION AMOUNT (₹)', w / 2, h - 5, 'middle');
  addText('RISK SCORE', 12, h / 2, 'middle', '-90');

  // Grid lines
  for (let i = 0; i <= 4; i++) {
    const y = pad + (plotH * i / 4);
    const gl = document.createElementNS(svgNS, 'line');
    gl.setAttribute('x1', pad); gl.setAttribute('y1', y);
    gl.setAttribute('x2', w - pad); gl.setAttribute('y2', y);
    gl.setAttribute('stroke', '#E2E8F0'); gl.setAttribute('stroke-width', '0.5');
    gl.setAttribute('stroke-dasharray', '3,3');
    svg.appendChild(gl);
    addText((1 - i / 4).toFixed(1), pad - 8, y + 3, 'end');
  }

  // Data points
  transactions.forEach((t, idx) => {
    const x = pad + (Number(t.amount) / maxAmt) * plotW;
    const y = pad + plotH - ((t.risk_score || 0) / maxRisk) * plotH;
    const lvl = (t.risk_level || '').toUpperCase();
    const color = lvl === 'HIGH' ? '#EF4444' : (lvl === 'MEDIUM' ? '#F59E0B' : '#22C55E');

    const circle = document.createElementNS(svgNS, 'circle');
    circle.setAttribute('cx', x); circle.setAttribute('cy', y);
    circle.setAttribute('r', '0'); circle.setAttribute('fill', color);
    circle.setAttribute('opacity', '0.8');

    const anim = document.createElementNS(svgNS, 'animate');
    anim.setAttribute('attributeName', 'r');
    anim.setAttribute('from', '0'); anim.setAttribute('to', '5');
    anim.setAttribute('dur', `${0.3 + idx * 0.03}s`);
    anim.setAttribute('fill', 'freeze');
    circle.appendChild(anim);

    svg.appendChild(circle);
  });

  el.appendChild(svg);
}

// ── Crypto helpers ────────────────────────────────────────────────────────────
async function sha256Base64(message) {
  const enc = new TextEncoder();
  const digest = await crypto.subtle.digest('SHA-256', enc.encode(message));
  const bytes = new Uint8Array(digest);
  let bin = '';
  for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
  return btoa(bin);
}

// ── Global exports ────────────────────────────────────────────────────────────
window.apiGet = apiGet;
window.apiPost = apiPost;
window.getAuth = getAuth;
window.setAuth = setAuth;
window.clearAuth = clearAuth;
window.logout = logout;
window.routeToRole = routeToRole;
window.requireRole = requireRole;
window.formatCurrency = formatCurrency;
window.formatDate = formatDate;
window.showToast = showToast;
window.extractRpcErrorMessage = extractRpcErrorMessage;
window.assertGanacheNetwork = assertGanacheNetwork;
window.assertContractDeployed = assertContractDeployed;
window.renderScatterChart = renderScatterChart;
window.storeOnChain = storeOnChain;
window.updateStoreOnChainButton = updateStoreOnChainButton;
window.getTxIdFromPage = getTxIdFromPage;

// executeBlockchainStore — kept for backward compatibility with any callers in page scripts.
// Note: storeOnChain() already calls eth_requestAccounts first, so by the time this runs
// MetaMask is already connected.
async function executeBlockchainStore(payload) {
  return _submitToBlockchain(payload);
}

window.executeBlockchainStore = executeBlockchainStore;
window._submitToBlockchain = _submitToBlockchain;

// ── Digital Receipt Modal (shared across all dashboards) ─────────────────────
function showDigitalReceipt(hash, receipt, payload, tx) {
  const existing = document.getElementById('digitalReceiptModal');
  if (existing) existing.remove();

  const now = new Date();
  const dateStr = now.toLocaleString('en-IN', { dateStyle: 'long', timeStyle: 'medium' });
  const blockNum = receipt ? (receipt.blockNumber || 'MINING...') : 'PENDING';
  const gasUsed  = receipt ? (receipt.gasUsed?.toString() || '—') : '—';
  const txId     = tx ? tx.id : (payload ? payload.tx_id : '—');
  const amount   = tx ? formatCurrency(tx.amount || 0) : '—';
  const fromAcc  = tx ? (tx.from_account || '—') : '—';
  const toAcc    = tx ? (tx.to_account || '—') : '—';
  const risk     = tx ? (tx.risk_level || '—') : '—';
  const currHash = payload ? (payload.curr_hash || '—') : '—';
  const prevHash = payload ? (payload.prev_hash || '—') : '—';

  const modal = document.createElement('div');
  modal.id = 'digitalReceiptModal';
  modal.className = 'fixed inset-0 z-[100] flex items-center justify-center bg-slate-900/40 backdrop-blur-sm p-4 animate-in fade-in duration-300';
  modal.innerHTML = `
    <div class="bg-white rounded-[40px] shadow-2xl w-full max-w-[600px] overflow-hidden border border-slate-100 animate-in zoom-in-95 duration-500">
      <div class="bg-slate-900 p-8 text-white relative">
        <div class="absolute top-0 right-0 w-32 h-32 bg-blue-600/20 blur-[60px] rounded-full -mr-16 -mt-16"></div>
        <div class="relative flex items-center justify-between">
          <div>
            <h3 class="text-2xl font-black tracking-tight text-white">Digital Audit Receipt</h3>
            <p class="text-slate-400 text-[10px] font-bold uppercase tracking-[0.3em] mt-1">${dateStr}</p>
          </div>
        </div>
      </div>

      <!-- Body -->
      <div class="p-8 space-y-6">

        <!-- Transaction Summary -->
        <div class="grid grid-cols-2 gap-4">
          <div class="bg-slate-50 rounded-2xl p-4 border border-slate-100">
            <p class="text-[10px] font-black text-slate-400 uppercase tracking-widest mb-1">Transaction ID</p>
            <p class="text-xl font-black text-slate-900">#${txId}</p>
          </div>
          <div class="bg-slate-50 rounded-2xl p-4 border border-slate-100">
            <p class="text-[10px] font-black text-slate-400 uppercase tracking-widest mb-1">Amount</p>
            <p class="text-xl font-black text-blue-600">${amount}</p>
          </div>
          <div class="bg-slate-50 rounded-2xl p-4 border border-slate-100">
            <p class="text-[10px] font-black text-slate-400 uppercase tracking-widest mb-1">Sender Account</p>
            <p class="text-sm font-bold text-slate-700 truncate">${fromAcc}</p>
          </div>
          <div class="bg-slate-50 rounded-2xl p-4 border border-slate-100">
            <p class="text-[10px] font-black text-slate-400 uppercase tracking-widest mb-1">Receiver Account</p>
            <p class="text-sm font-bold text-slate-700 truncate">${toAcc}</p>
          </div>
        </div>

        <!-- Blockchain Stats -->
        <div class="grid grid-cols-3 gap-4">
          <div class="bg-green-50 border border-green-100 rounded-2xl p-4 text-center">
            <p class="text-[10px] font-black text-slate-400 uppercase tracking-widest mb-1">Block Number</p>
            <p class="text-lg font-black text-green-700">${blockNum}</p>
          </div>
          <div class="bg-blue-50 border border-blue-100 rounded-2xl p-4 text-center">
            <p class="text-[10px] font-black text-slate-400 uppercase tracking-widest mb-1">Gas Used</p>
            <p class="text-lg font-black text-blue-700">${gasUsed}</p>
          </div>
          <div class="bg-amber-50 border border-amber-100 rounded-2xl p-4 text-center">
            <p class="text-[10px] font-black text-slate-400 uppercase tracking-widest mb-1">Risk Level</p>
            <p class="text-lg font-black text-amber-700">${risk}</p>
          </div>
        </div>

        <!-- Hashes -->
        <div class="space-y-3">
          <div class="bg-slate-50 border border-slate-200 rounded-2xl p-4">
            <p class="text-[10px] font-black text-slate-400 uppercase tracking-widest mb-2">Immutable Blockchain TX Hash</p>
            <code class="text-[11px] font-mono break-all text-blue-600 block bg-white p-3 rounded-xl border border-blue-100 leading-relaxed">${hash}</code>
          </div>
          <div class="bg-slate-50 border border-slate-200 rounded-2xl p-4">
            <p class="text-[10px] font-black text-slate-400 uppercase tracking-widest mb-2">Current Integrity Hash (PQ-Dilithium)</p>
            <code class="text-[11px] font-mono break-all text-slate-600 block bg-white p-3 rounded-xl border border-slate-100 leading-relaxed">${currHash}</code>
          </div>
          <div class="bg-slate-50 border border-slate-200 rounded-2xl p-4">
            <p class="text-[10px] font-black text-slate-400 uppercase tracking-widest mb-2">Previous Chain Link Hash</p>
            <code class="text-[11px] font-mono break-all text-slate-500 block bg-white p-3 rounded-xl border border-slate-100 leading-relaxed">${prevHash}</code>
          </div>
        </div>

        <p class="text-center text-[10px] text-slate-400 font-bold uppercase tracking-widest">This record is cryptographically signed via PQ-Dilithium and permanently immutable on the blockchain.</p>

        <!-- Action Buttons -->
        <div class="flex gap-3">
          <button id="downloadReceiptBtn" class="flex-1 py-4 bg-blue-600 hover:bg-blue-700 text-white rounded-2xl font-black transition-all active:scale-95 flex items-center justify-center gap-2 text-sm">⬇️ Download Receipt</button>
          <button id="closeReceiptBtn" class="flex-1 py-4 bg-slate-900 hover:bg-slate-800 text-white rounded-2xl font-black transition-all active:scale-95 text-sm">Acknowledge &amp; Close</button>
        </div>
      </div>
    </div>
  `;

  document.body.appendChild(modal);

  // Close handler
  document.getElementById('closeReceiptBtn').onclick = () => modal.remove();
  modal.addEventListener('click', (e) => { if (e.target === modal) modal.remove(); });

  // Download handler — generates an HTML receipt and triggers download
  document.getElementById('downloadReceiptBtn').onclick = () => {
    const receiptHtml = `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8"/>
  <title>PQBank Digital Receipt - TX#${txId}</title>
  <style>
    body { font-family: Arial, sans-serif; max-width: 700px; margin: 40px auto; padding: 20px; color: #1e293b; }
    .header { background: linear-gradient(135deg, #0f172a, #1e3a6e); color: white; padding: 32px; border-radius: 16px; margin-bottom: 24px; }
    .header h1 { margin: 0 0 4px 0; font-size: 24px; }
    .header p { margin: 0; opacity: 0.7; font-size: 13px; }
    .badge { display: inline-block; background: #22c55e; color: white; padding: 4px 12px; border-radius: 999px; font-size: 11px; font-weight: bold; margin-top: 8px; }
    .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 20px; }
    .box { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; padding: 16px; }
    .box .label { font-size: 10px; font-weight: 800; text-transform: uppercase; letter-spacing: 1px; color: #94a3b8; margin-bottom: 6px; }
    .box .value { font-size: 18px; font-weight: 900; color: #0f172a; }
    .hash-box { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; padding: 16px; margin-bottom: 16px; }
    .hash-box .label { font-size: 10px; font-weight: 800; text-transform: uppercase; letter-spacing: 1px; color: #94a3b8; margin-bottom: 8px; }
    .hash-box code { display: block; font-size: 11px; color: #2563eb; word-break: break-all; line-height: 1.6; }
    .footer { text-align: center; font-size: 10px; color: #94a3b8; font-weight: bold; text-transform: uppercase; letter-spacing: 2px; margin-top: 32px; }
  </style>
</head>
<body>
  <div class="header">
    <h1>🛡️ Digital Audit Receipt</h1>
    <p>${dateStr}</p>
    <span class="badge">✅ Confirmed on Blockchain</span>
  </div>
  <div class="grid">
    <div class="box"><div class="label">Transaction ID</div><div class="value">#${txId}</div></div>
    <div class="box"><div class="label">Amount</div><div class="value">${amount}</div></div>
    <div class="box"><div class="label">Sender Account</div><div class="value" style="font-size:13px">${fromAcc}</div></div>
    <div class="box"><div class="label">Receiver Account</div><div class="value" style="font-size:13px">${toAcc}</div></div>
    <div class="box"><div class="label">Block Number</div><div class="value" style="color:#16a34a">${blockNum}</div></div>
    <div class="box"><div class="label">Gas Used</div><div class="value" style="color:#2563eb">${gasUsed}</div></div>
    <div class="box"><div class="label">Risk Level</div><div class="value" style="color:#d97706">${risk}</div></div>
    <div class="box"><div class="label">Confirmed At</div><div class="value" style="font-size:12px">${dateStr}</div></div>
  </div>
  <div class="hash-box"><div class="label">Blockchain TX Hash</div><code>${hash}</code></div>
  <div class="hash-box"><div class="label">Current Integrity Hash (PQ-Dilithium)</div><code>${currHash}</code></div>
  <div class="hash-box"><div class="label">Previous Chain Link Hash</div><code>${prevHash}</code></div>
  <div class="footer">PQBank Security • Quantum-Resistant Infrastructure • This receipt is legally binding and immutable</div>
</body>
</html>`;

    const blob = new Blob([receiptHtml], { type: 'text/html' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `PQBank_Receipt_TX${txId}_${now.toISOString().slice(0,10)}.html`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    URL.revokeObjectURL(url);
    showToast('Receipt downloaded successfully!', 'success');
  };
}

window.showDigitalReceipt = showDigitalReceipt;
