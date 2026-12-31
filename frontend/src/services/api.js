let csrfToken = '';
let activeController = typeof AbortController !== 'undefined' ? new AbortController() : null;

export function abortActiveRequests() {
  if (activeController) {
    activeController.abort();
    activeController = new AbortController();
  }
}

export function setCsrfToken(token) {
  csrfToken = token || '';
}

export function getCsrfToken() {
  return csrfToken;
}

export async function apiRequest(path, options = {}) {
  const { method = 'GET', body, headers = {}, isFormData = false, skipAbort = false } = options;
  const reqHeaders = { ...headers };

  if (csrfToken && ['POST', 'PUT', 'PATCH', 'DELETE'].includes(method.toUpperCase())) {
    reqHeaders['X-CSRF-Token'] = csrfToken;
  }

  let payload = body;
  if (body && !isFormData && typeof body === 'object' && !(typeof FormData !== 'undefined' && body instanceof FormData)) {
    reqHeaders['Content-Type'] = 'application/json';
    payload = JSON.stringify(body);
  }

  const res = await fetch(path, {
    method,
    headers: reqHeaders,
    body: payload,
    credentials: 'include',
    signal: !skipAbort && activeController ? activeController.signal : undefined,
  });

  const contentType = res.headers.get('content-type') || '';
  if (!res.ok) {
    let errMsg = `Request failed (${res.status})`;
    if (contentType.includes('application/json')) {
      const errData = await res.json().catch(() => ({}));
      errMsg = errData?.error || errData?.message || errMsg;
    }
    const err = new Error(errMsg);
    err.status = res.status;
    throw err;
  }

  if (contentType.includes('application/json')) {
    return res.json();
  }
  return res;
}

export async function apiDownload(path, filename) {
  const res = await fetch(path, { credentials: 'include' });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err?.error || err?.message || `Download failed (${res.status})`);
  }
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
