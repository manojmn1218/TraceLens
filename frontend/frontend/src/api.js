const rawApiUrl = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

export const API_URL = rawApiUrl.replace(/\/+$/, "");

export async function apiFetch(path, options) {
  const response = await fetch(`${API_URL}${path}`, options);
  const raw = await response.text();
  let data = {};

  if (raw) {
    try {
      data = JSON.parse(raw);
    } catch {
      data = { detail: raw };
    }
  }

  if (!response.ok) {
    throw new Error(data.detail || `Request failed (HTTP ${response.status})`);
  }

  return data;
}

export function formatLatency(seconds, fallback = "—", preferSeconds = false) {
  if (seconds == null) return fallback;
  if (preferSeconds && seconds >= 1) return `${seconds.toFixed(2)} s`;
  return `${(seconds * 1000).toFixed(0)} ms`;
}
