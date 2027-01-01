/** Whether the prediction API can answer right now.
 *
 *  `waking` is separate from `offline` because the free host puts the API to
 *  sleep when idle: the first visitor is waiting, not looking at a fault. */
export type BackendStatus = 'connecting' | 'waking' | 'online' | 'offline';

export const STATUS_LABEL: Record<BackendStatus, string> = {
  connecting: 'Connecting',
  waking: 'Waking',
  online: 'Online',
  offline: 'Offline',
};

export const STATUS_DOT: Record<BackendStatus, string> = {
  connecting: 'bg-slate-400 animate-pulse',
  waking: 'bg-amber-400 animate-pulse',
  online: 'bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.6)]',
  offline: 'bg-slate-500',
};
