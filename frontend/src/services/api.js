const BASE = import.meta.env.VITE_API_URL || "/api";
const TOKEN_KEY = "careerpilot_token";

export class ApiError extends Error {
  constructor(message, status, details) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.details = details;
  }
}

export function getToken() {
  return localStorage.getItem(TOKEN_KEY) || "";
}

export function setToken(token) {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

async function request(path, { method = "GET", body, isForm = false, signal } = {}) {
  const headers = {};
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;

  let payload;
  if (isForm) {
    payload = body;
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    payload = JSON.stringify(body);
  }

  let response;
  try {
    response = await fetch(`${BASE}${path}`, { method, headers, body: payload, signal });
  } catch (error) {
    if (error.name === "AbortError") throw error;
    throw new ApiError("Cannot reach the server. Is the Flask API running?", 0);
  }

  const text = await response.text();
  let data = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    data = null;
  }

  if (!response.ok) {
    const message =
      data?.error ||
      (data?.details?.length ? data.details[0].message : `Request failed (${response.status})`);
    throw new ApiError(message, response.status, data?.details);
  }
  return data;
}

export const api = {
  get: (path, options) => request(path, options),
  post: (path, body, options = {}) => request(path, { ...options, method: "POST", body }),
  patch: (path, body, options = {}) => request(path, { ...options, method: "PATCH", body }),
  del: (path, options = {}) => request(path, { ...options, method: "DELETE" }),
  upload: (path, formData) => request(path, { method: "POST", body: formData, isForm: true }),
};

/** Subscribe to a background agent job. Returns an unsubscribe function. */
export function subscribeToTask(taskId, { onProgress, onDone, onFailed } = {}) {
  const token = encodeURIComponent(getToken());
  const source = new EventSource(`${BASE}/events/${taskId}?token=${token}`);
  let finished = false;

  source.addEventListener("progress", (event) => {
    try {
      onProgress?.(JSON.parse(event.data));
    } catch {
      /* ignore malformed frame */
    }
  });
  const close = (callback) => {
    if (finished) return;
    finished = true;
    source.close();
    callback?.();
  };
  source.addEventListener("done", () => close(onDone));
  source.addEventListener("failed", () => close(onFailed));
  source.addEventListener("timeout", () => close(onFailed));
  source.addEventListener("error", () => close(onFailed));

  return () => close();
}
