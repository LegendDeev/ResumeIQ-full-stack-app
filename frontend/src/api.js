function resolveApiBase() {
  if (import.meta.env.VITE_API_BASE) {
    return import.meta.env.VITE_API_BASE.replace(/\/+$/, "");
  }
  if (import.meta.env.VITE_API_HOST) {
    const host = import.meta.env.VITE_API_HOST.replace(/^https?:\/\//, "").replace(/\/+$/, "");
    return `https://${host}/api`;
  }
  return "/api";
}

const API_BASE = resolveApiBase();

export function getToken() {
  return localStorage.getItem("resumeiq_token");
}

export function setAuthSession(token, user) {
  localStorage.setItem("resumeiq_token", token);
  localStorage.setItem("resumeiq_user", JSON.stringify(user));
}

export function clearAuthSession() {
  localStorage.removeItem("resumeiq_token");
  localStorage.removeItem("resumeiq_user");
}

export function getStoredUser() {
  const raw = localStorage.getItem("resumeiq_user");
  if (!raw) return null;
  try {
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

async function request(path, options = {}) {
  const token = getToken();
  const headers = { ...(options.headers || {}) };
  if (!(options.body instanceof FormData) && !headers["Content-Type"]) {
    headers["Content-Type"] = "application/json";
  }
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (res.status === 401 && !path.startsWith("/auth/login")) {
    clearAuthSession();
  }

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (data.detail) {
        message = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail);
      }
      if (data.correlation_id) {
        message += ` (Ref: ${data.correlation_id})`;
      }
    } catch {
      // ignore non-json error body
    }
    throw new Error(message);
  }

  const contentType = res.headers.get("content-type") || "";
  if (contentType.includes("application/pdf")) {
    return res.blob();
  }
  return res.json();
}

export const api = {
  // Auth
  register: (body) => request("/auth/register", { method: "POST", body: JSON.stringify(body) }),
  login: (body) => request("/auth/login", { method: "POST", body: JSON.stringify(body) }),
  requestReset: (email) =>
    request("/auth/password-reset/request", { method: "POST", body: JSON.stringify({ email }) }),
  confirmReset: (token, new_password) =>
    request("/auth/password-reset/confirm", {
      method: "POST",
      body: JSON.stringify({ token, new_password }),
    }),
  getMe: () => request("/auth/me"),
  updateMe: (body) => request("/auth/me", { method: "PUT", body: JSON.stringify(body) }),
  exportMe: () => request("/auth/me/export"),
  deleteMe: () => request("/auth/me", { method: "DELETE" }),

  // Resumes
  uploadResume: (formData) => request("/resume/upload", { method: "POST", body: formData }),
  listResumes: () => request("/resume/list"),
  getAnalysis: (id) => request(`/resume/${id}/analysis`),
  updateProfile: (id, body) =>
    request(`/resume/${id}/profile`, { method: "PUT", body: JSON.stringify(body) }),
  downloadPdfReport: (id) => request(`/resume/${id}/report/pdf`),
  deleteResume: (id) => request(`/resume/${id}`, { method: "DELETE" }),

  // Jobs & Matching
  listJobs: (mineOnly = false) => request(`/jobs?mine_only=${mineOnly}`),
  createJob: (body) => request("/jobs", { method: "POST", body: JSON.stringify(body) }),
  updateJob: (id, body) => request(`/jobs/${id}`, { method: "PUT", body: JSON.stringify(body) }),
  deleteJob: (id) => request(`/jobs/${id}`, { method: "DELETE" }),
  extractJobSkills: (description) =>
    request("/jobs/extract-skills", { method: "POST", body: JSON.stringify({ description }) }),
  getMatches: (params = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") qs.set(k, String(v));
    });
    return request(`/jobs/matches?${qs.toString()}`);
  },
  toggleBookmark: (matchId) => request(`/jobs/matches/${matchId}/bookmark`, { method: "POST" }),

  // Recruiter
  getRankedCandidates: (jobId, params = {}) => {
    const qs = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "" && v !== false) qs.set(k, String(v));
    });
    return request(`/jobs/${jobId}/candidates?${qs.toString()}`);
  },
  toggleShortlist: (jobId, resumeId) =>
    request(`/jobs/${jobId}/candidates/${resumeId}/shortlist`, { method: "POST" }),

  // Admin
  adminStats: () => request("/admin/stats"),
  adminUsers: () => request("/admin/users"),
  adminToggleUser: (id, is_active) =>
    request(`/admin/users/${id}`, { method: "PATCH", body: JSON.stringify({ is_active }) }),
  adminDeleteUser: (id) => request(`/admin/users/${id}`, { method: "DELETE" }),
  adminSkills: () => request("/admin/skills"),
  adminAddSkill: (body) => request("/admin/skills", { method: "POST", body: JSON.stringify(body) }),
  adminUpdateSkill: (id, body) =>
    request(`/admin/skills/${id}`, { method: "PUT", body: JSON.stringify(body) }),
  adminMergeSkills: (source_skill_id, target_skill_id) =>
    request("/admin/skills/merge", {
      method: "POST",
      body: JSON.stringify({ source_skill_id, target_skill_id }),
    }),
  adminSettings: () => request("/admin/settings"),
  adminUpdateWeights: (body) =>
    request("/admin/settings/weights", { method: "PUT", body: JSON.stringify(body) }),
  adminUpdateRubric: (body) =>
    request("/admin/settings/rubric", { method: "PUT", body: JSON.stringify(body) }),
  adminImportJobsCsv: (formData) =>
    request("/admin/jobs/import", { method: "POST", body: formData }),
  adminLogs: () => request("/admin/logs"),
};
