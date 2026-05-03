import { useState, useEffect, useCallback } from 'react';
import axios from 'axios';

// Vite uses import.meta.env, CRA used process.env
// Both fall back to '' (relative URL) which works with the dev proxy
const BASE = (typeof import.meta !== 'undefined' && import.meta.env?.VITE_API_URL) || '';

export function useApi(path, opts = {}) {
  const [data,    setData]    = useState(null);
  const [loading, setLoading] = useState(true);
  const [error,   setError]   = useState(null);

  const refetch = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await axios.get(`${BASE}/api${path}`);
      setData(res.data);
    } catch (e) {
      setError(e.message);
    } finally {
      setLoading(false);
    }
  }, [path]);

  useEffect(() => {
    if (!opts.skip) refetch();
    if (opts.interval) {
      const id = setInterval(refetch, opts.interval);
      return () => clearInterval(id);
    }
  }, [refetch, opts.skip, opts.interval]);

  return { data, loading, error, refetch };
}

export async function post(path, body = {}) {
  const res = await axios.post(`${BASE}/api${path}`, body);
  return res.data;
}

export async function uploadCSV(file) {
  const fd = new FormData();
  fd.append('file', file);
  const res = await axios.post(`${BASE}/api/upload-csv`, fd);
  return res.data;
}
