import { useState, useEffect, useCallback, useRef } from 'react';
import axios from 'axios';

const BASE = (typeof import.meta !== 'undefined' && import.meta.env?.VITE_API_URL) || '';
/** Keep data reasonably fresh without creating request storms. */
const DEFAULT_TTL_MS = 30 * 1000;

const cache = new Map();
const subscribers = new Map();

function getEntry(key) {
  let entry = cache.get(key);
  if (!entry) {
    entry = { data: null, ts: 0, etag: null, inflight: null, error: null };
    cache.set(key, entry);
  }
  return entry;
}

function notify(key) {
  const subs = subscribers.get(key);
  if (subs) subs.forEach(fn => fn());
}

function subscribe(key, fn) {
  if (!subscribers.has(key)) subscribers.set(key, new Set());
  subscribers.get(key).add(fn);
  return () => {
    const subs = subscribers.get(key);
    if (subs) {
      subs.delete(fn);
      if (subs.size === 0) subscribers.delete(key);
    }
  };
}

async function fetchPath(path, { force = false, ttl = DEFAULT_TTL_MS, signal } = {}) {
  const key = path;
  const entry = getEntry(key);
  const fresh = entry.data !== null && Date.now() - entry.ts < ttl;

  if (fresh && !force) return entry.data;
  if (entry.inflight) return entry.inflight;

  const headers = entry.etag ? { 'If-None-Match': entry.etag } : {};
  entry.inflight = (async () => {
    try {
      const res = await axios.get(`${BASE}/api${path}`, {
        headers,
        signal,
        validateStatus: s => (s >= 200 && s < 300) || s === 304,
      });
      if (res.status === 304) {
        entry.ts = Date.now();
      } else {
        entry.data  = res.data;
        entry.ts    = Date.now();
        entry.etag  = res.headers?.etag || null;
        entry.error = null;
      }
      notify(key);
      return entry.data;
    } catch (e) {
      if (axios.isCancel?.(e) || e.name === 'CanceledError') return entry.data;
      entry.error = e.message || 'Request failed';
      notify(key);
      throw e;
    } finally {
      entry.inflight = null;
    }
  })();
  return entry.inflight;
}

/** Background refresh after cache invalidation — keeps prior payload until new data arrives */
function queueRefresh(key) {
  Promise.resolve()
    .then(() => fetchPath(key, { force: true }).catch(() => {}));
}

export function useApi(path, opts = {}) {
  const ttl = opts.ttl ?? DEFAULT_TTL_MS;
  const revalidateOnFocus = opts.revalidateOnFocus ?? true;
  const initial = getEntry(path);
  const [data,    setData]    = useState(initial.data);
  const [loading, setLoading] = useState(initial.data === null);
  const [error,   setError]   = useState(null);
  const abortRef = useRef(null);
  const lastFocusRef = useRef(0);

  const refetch = useCallback(async ({ force = true, silent = false } = {}) => {
    const entry = getEntry(path);
    if (silent && entry.inflight) return entry.inflight;
    if (!silent) abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;
    if (!silent) {
      setLoading(true);
      setError(null);
    }
    try {
      const fresh = await fetchPath(path, { force, ttl, signal: controller.signal });
      if (!controller.signal.aborted) {
        setData(fresh);
        if (silent) setError(null);
      }
    } catch (e) {
      if (!controller.signal.aborted && !silent) setError(e.message || 'Request failed');
    } finally {
      if (!controller.signal.aborted && !silent) setLoading(false);
    }
  }, [path, ttl]);

  useEffect(() => {
    const unsubscribe = subscribe(path, () => {
      const entry = getEntry(path);
      setData(entry.data);
      setError(entry.error);
    });

    if (!opts.skip) {
      const entry = getEntry(path);
      setData(entry.data);
      setError(entry.error);
      if (entry.data !== null) {
        setLoading(false);
        /* Cached objects like {available:false} are truthy — always revalidate once in the background per visit
           (matches PriceIQ behaviour: one GET per screen open) without blanking the UI. */
        refetch({ force: true, silent: true });
      } else {
        refetch({ force: true, silent: false });
      }
    }

    let intervalId = null;
    if (opts.interval) {
      const tick = () => {
        if (typeof document !== 'undefined' && document.hidden) return;
        refetch({ force: true, silent: true });
      };
      intervalId = setInterval(tick, opts.interval);
    }

    const onFocus = () => {
      if (!revalidateOnFocus) return;
      const now = Date.now();
      // Prevent duplicate focus/visibility events from spamming requests.
      if (now - lastFocusRef.current < 1500) return;
      lastFocusRef.current = now;
      refetch({ force: true, silent: true });
    };

    const onVisibilityChange = () => {
      if (typeof document !== 'undefined' && !document.hidden) onFocus();
    };
    if (typeof window !== 'undefined' && typeof document !== 'undefined') {
      window.addEventListener('focus', onFocus);
      document.addEventListener('visibilitychange', onVisibilityChange);
    }

    return () => {
      unsubscribe();
      if (intervalId) clearInterval(intervalId);
      abortRef.current?.abort();
      if (typeof window !== 'undefined' && typeof document !== 'undefined') {
        window.removeEventListener('focus', onFocus);
        document.removeEventListener('visibilitychange', onVisibilityChange);
      }
    };
  }, [path, ttl, opts.skip, opts.interval, revalidateOnFocus, refetch]);

  return { data, loading, error, refetch };
}

export async function post(path, body = {}) {
  const res = await axios.post(`${BASE}/api${path}`, body);
  return res.data;
}

export async function uploadCSV(file) {
  const fd = new FormData();
  fd.append('file', file);
  try {
    const res = await axios.post(`${BASE}/api/upload-csv`, fd);
    return res.data;
  } catch (e) {
    const detail = e?.response?.data?.detail;
    if (detail) throw new Error(detail);
    throw e;
  }
}

export function invalidateApiCache(prefix) {
  const touch = (key, entry) => {
    entry.ts = 0;
    entry.etag = null;
    queueRefresh(key);
  };

  if (!prefix) {
    cache.forEach((entry, key) => touch(key, entry));
    return;
  }
  for (const [key, entry] of cache.entries()) {
    if (key.startsWith(prefix)) touch(key, entry);
  }
}
