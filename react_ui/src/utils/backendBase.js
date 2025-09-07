export function getBackendBase() {
  const env = (process.env.REACT_APP_BACKEND_BASE_URL || '').trim();
  if (env) {
    try {
      const u = new URL(env.startsWith('http') ? env : `http://${env}`);
      return `${u.protocol}//${u.host}`.replace(/\/$/, '');
    } catch {
      // fall through
    }
  }
  try {
    // Dev fallback: switch CRA 3000 to backend 5001
    const origin = window.location.origin;
    if (origin.includes(':3000')) return origin.replace(':3000', ':5001');
    return origin;
  } catch {
    return 'http://127.0.0.1:5001';
  }
}

export function buildBackendUrl(path = '/', params) {
  const base = getBackendBase();
  try {
    const url = new URL(path.startsWith('/') ? path : `/${path}`, base);
    if (params && typeof params === 'object') {
      Object.entries(params).forEach(([k, v]) => {
        if (v !== undefined && v !== null) url.searchParams.set(k, String(v));
      });
    }
    return url.toString();
  } catch {
    return `${base}${path.startsWith('/') ? path : '/' + path}`;
  }
}

