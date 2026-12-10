const API_BASE = '/api';
const AUTH_PAGE = /\/(login|register|forgot-password|reset-password|change-password)\.html$/;

async function apiFetch(path, options = {}) {
  const token = localStorage.getItem('af_token');
  const headers = { 'Content-Type': 'application/json', ...(options.headers || {}) };
  if (token) headers['Authorization'] = `Bearer ${token}`;

  const res = await fetch(API_BASE + path, { ...options, headers });
  const data = await res.json().catch(() => ({}));

  if (!res.ok) {
    // Staff password change required — redirect
    if (res.status === 403 && data.must_change_password) {
      window.location.href = '/admin/change-password.html';
      return null;
    }
    // Session expired or revoked (a password change bumps the token version):
    // clear it and go back to the right login page instead of leaving the
    // page spinning. Login and password pages show their own errors.
    if (res.status === 401 && token && !AUTH_PAGE.test(window.location.pathname)) {
      const staff = window.location.pathname.startsWith('/admin/');
      ['af_token', 'af_user', 'af_role'].forEach(k => localStorage.removeItem(k));
      window.location.href = staff ? '/admin/login.html' : '/auth/login.html';
      return null;
    }
    throw { status: res.status, message: data.error || 'Request failed', data };
  }
  return data;
}

const api = {
  get: (path) => apiFetch(path),
  post: (path, body) => apiFetch(path, { method: 'POST', body: JSON.stringify(body) }),
  put: (path, body) => apiFetch(path, { method: 'PUT', body: JSON.stringify(body) }),
  del: (path) => apiFetch(path, { method: 'DELETE' }),
};

window.api = api;

function escapeHtml(str) {
  if (str == null) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}
window.escapeHtml = escapeHtml;
