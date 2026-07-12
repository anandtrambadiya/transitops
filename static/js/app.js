/* ============================================================
   MOVESYNC — Global JS
   Shared across all pages via base.html
   ============================================================ */

/* ============================================================
   LOGIN PAGE LOGIC
   ============================================================ */
const MAX_ATTEMPTS = 5;
let attempts = 0;
let isRequestMode = false;

function updateDots() {
  for (let i = 1; i <= 5; i++) {
    const dot = document.getElementById('d' + i);
    if (dot) dot.classList.toggle('used', i <= attempts);
  }
  const leftEl = document.getElementById('attemptsLeft');
  if (leftEl) leftEl.textContent = (MAX_ATTEMPTS - attempts) + ' left';
  const bar = document.getElementById('attemptsBar');
  if (bar) bar.classList.toggle('show', attempts > 0);
}

function lockAccount() {
  hide('mainForm'); hide('formHead');
  removeClass('alertBox', 'show');
  removeClass('attemptsBar', 'show');
  addClass('lockedScreen', 'show');
  addClass('formCard', 'locked-border');
}

function doSignIn() {
  const email = val('f-email');
  const pass  = val('f-pass');
  const role  = val('f-role');

  clearAlert();

  if (!email || !pass || !role) {
    showAlert('Please fill in all fields before continuing.');
    return;
  }

  const btn = document.getElementById('mainBtn');
  setLoading(btn, 'Signing in…');

  fetch('/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email, password: pass, role,
      remember: document.getElementById('f-remember')?.checked || false })
  })
  .then(r => r.json())
  .then(data => {
    resetBtn(btn, arrowIcon(), 'Sign in');
    if (data.success) { window.location.href = data.redirect; return; }

    attempts++;
    updateDots();

    if (attempts >= MAX_ATTEMPTS) {
      fetch('/lock-account', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email })
      });
      lockAccount();
      return;
    }

    const left = MAX_ATTEMPTS - attempts;
    showAlert(`Invalid credentials. <strong>${left} attempt${left === 1 ? '' : 's'} remaining</strong> before your account is locked.`);
    addClass('formCard', 'shake');
    setTimeout(() => removeClass('formCard', 'shake'), 400);
  })
  .catch(() => {
    resetBtn(btn, arrowIcon(), 'Sign in');
    showAlert('Something went wrong. Please try again.');
  });
}

function switchToRequest() {
  isRequestMode = true;
  setText('headTitle', 'Request access');
  setText('headSub', 'An admin will review and approve your account.');
  show('nameField'); show('nameHint');
  hide('metaRow');
  setText('mainBtnLabel', 'Request access');
  hide('switchBtn');
  addClass('backBtn', 'visible');
  clearAlert();
  removeClass('attemptsBar', 'show');
}

function goBack() {
  isRequestMode = false;
  setText('headTitle', 'Welcome back');
  setText('headSub', 'Sign in to your MoveSync workspace');
  hide('nameField'); hide('nameHint');
  show('metaRow');
  setText('mainBtnLabel', 'Sign in');
  show('switchBtn');
  removeClass('backBtn', 'visible');
  clearAlert();
  show('mainForm'); show('formHead');
  hide('statusCard');
  const nameEl = document.getElementById('f-name');
  if (nameEl) nameEl.value = '';
  if (attempts > 0) addClass('attemptsBar', 'show');
}

function doRequest() {
  const name  = val('f-name');
  const email = val('f-email');
  const pass  = val('f-pass');
  const role  = val('f-role');

  clearAlert();

  if (!name || !email || !pass || !role) {
    showAlert('Please fill in all fields to request access.');
    return;
  }
  if (pass.length < 8) {
    showAlert('Password must be at least 8 characters.');
    return;
  }

  const btn = document.getElementById('mainBtn');
  setLoading(btn, 'Sending…');

  fetch('/request-access', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, email, password: pass, role })
  })
  .then(r => r.json())
  .then(data => {
    resetBtn(btn, sendIcon(), 'Request access');
    if (data.success) {
      hide('mainForm'); hide('formHead');
      removeClass('backBtn', 'visible');
      hide('nameHint');
      show('statusCard');
    } else {
      showAlert(data.message || 'Something went wrong. Please try again.');
    }
  })
  .catch(() => {
    resetBtn(btn, sendIcon(), 'Request access');
    showAlert('Something went wrong. Please try again.');
  });
}

function handleMain() {
  if (isRequestMode) doRequest();
  else doSignIn();
}

/* ============================================================
   UTILITY HELPERS
   ============================================================ */
function val(id) {
  const el = document.getElementById(id);
  return el ? el.value.trim() : '';
}

function show(id) {
  const el = document.getElementById(id);
  if (el) el.style.display = '';
}

function hide(id) {
  const el = document.getElementById(id);
  if (el) el.style.display = 'none';
}

function setText(id, text) {
  const el = document.getElementById(id);
  if (el) el.textContent = text;
}

function addClass(id, cls) {
  const el = document.getElementById(id);
  if (el) el.classList.add(cls);
}

function removeClass(id, cls) {
  const el = document.getElementById(id);
  if (el) el.classList.remove(cls);
}

function showAlert(msg) {
  const box = document.getElementById('alertBox');
  const msgEl = document.getElementById('alertMsg');
  if (box && msgEl) { msgEl.innerHTML = msg; box.classList.add('show'); }
}

function clearAlert() {
  removeClass('alertBox', 'show');
}

function setLoading(btn, label) {
  if (!btn) return;
  btn.disabled = true;
  btn.innerHTML = `<svg class="spin" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12a9 9 0 11-6.22-8.56"/></svg> ${label}`;
}

function resetBtn(btn, iconSvg, label) {
  if (!btn) return;
  btn.disabled = false;
  btn.innerHTML = `${iconSvg} <span id="mainBtnLabel">${label}</span>`;
}

function arrowIcon() {
  return `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="5" y1="12" x2="19" y2="12"/><polyline points="12 5 19 12 12 19"/></svg>`;
}

function sendIcon() {
  return `<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="22" y1="2" x2="11" y2="13"/><polygon points="22 2 15 22 11 13 2 9 22 2"/></svg>`;
}