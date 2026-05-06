import { useEffect, useRef } from 'react';
import { useApi, invalidateApiCache } from '../hooks/useApi.jsx';
import { STAGE_ORDER } from '../constants/pipelineStages.js';

const POLL_MS = 2500;

/**
 * Keeps dashboards in sync *only during/after pipeline execution*.
 * Idle navigation uses the session cache — no churn when switching tabs after a finished run.
 */
export default function PipelineOutputSync() {
  const { data: ps } = useApi('/pipeline/status', { interval: POLL_MS });
  const sigRef = useRef('');
  const prevStatusRef = useRef(null);

  useEffect(() => {
    if (!ps) return;

    const stages = ps.stages || {};
    const stageSig = STAGE_ORDER.map(s => `${s}:${stages[s]?.status ?? 'pending'}`).join('|');
    const sig = `${ps.started_at ?? ''}:${ps.status}:${stageSig}`;

    const neverRan =
      ps.status === 'idle' &&
      !ps.started_at &&
      STAGE_ORDER.every(s => (stages[s]?.status ?? 'pending') === 'pending');

    if (neverRan) {
      prevStatusRef.current = ps.status;
      sigRef.current = sig;
      return;
    }

    const prev = prevStatusRef.current;
    prevStatusRef.current = ps.status;

    /* Final bust exactly once when a run terminates */
    if (prev === 'running' && (ps.status === 'complete' || ps.status === 'failed')) {
      invalidateApiCache('');
      sigRef.current = sig;
      return;
    }

    /* Steady idle/complete/failed — do not invalidate (prevents navigation refetch storms) */
    if (ps.status !== 'running') {
      sigRef.current = sig;
      return;
    }

    /* In-flight run: invalidate only when stage state actually advances */
    if (sig === sigRef.current) return;
    sigRef.current = sig;
    invalidateApiCache('');
  }, [ps]);

  return null;
}
