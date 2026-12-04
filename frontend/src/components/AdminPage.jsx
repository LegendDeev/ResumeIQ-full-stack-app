import React, { useEffect, useState } from "react";
import { Users, Tags, Sliders, Activity, Upload, Trash2, GitMerge } from "lucide-react";
import { api } from "../api";

export default function AdminPage() {
  const [subTab, setSubTab] = useState("overview");
  const [stats, setStats] = useState(null);
  const [users, setUsers] = useState([]);
  const [skills, setSkills] = useState([]);
  const [logs, setLogs] = useState([]);
  const [weights, setWeights] = useState({ skill: 0.45, semantic: 0.30, experience: 0.15, education: 0.10 });
  const [rubric, setRubric] = useState({ format: 25, keywords: 35, content: 25, completeness: 15 });

  const [newSkill, setNewSkill] = useState({ skill_name: "", category: "Programming", aliases: "" });
  const [mergeSrc, setMergeSrc] = useState("");
  const [mergeTgt, setMergeTgt] = useState("");
  const [csvFile, setCsvFile] = useState(null);
  const [msg, setMsg] = useState("");
  const [error, setError] = useState("");

  const loadAll = async () => {
    setError("");
    try {
      const [st, us, sk, cfg, lg] = await Promise.all([
        api.adminStats(),
        api.adminUsers(),
        api.adminSkills(),
        api.adminSettings(),
        api.adminLogs(),
      ]);
      setStats(st);
      setUsers(us);
      setSkills(sk);
      setWeights(cfg.matching_weights);
      setRubric(cfg.ats_rubric_weights);
      setLogs(lg);
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handleToggleUser = async (u) => {
    setMsg("");
    setError("");
    try {
      await api.adminToggleUser(u.user_id, !u.is_active);
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleDeleteUser = async (id) => {
    setMsg("");
    setError("");
    try {
      await api.adminDeleteUser(id);
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleAddSkill = async (e) => {
    e.preventDefault();
    setMsg("");
    setError("");
    try {
      await api.adminAddSkill(newSkill);
      setNewSkill({ skill_name: "", category: "Programming", aliases: "" });
      setMsg("Skill added to taxonomy.");
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleMergeSkills = async (e) => {
    e.preventDefault();
    setMsg("");
    setError("");
    try {
      const res = await api.adminMergeSkills(Number(mergeSrc), Number(mergeTgt));
      setMsg(res.message);
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleSaveWeights = async (e) => {
    e.preventDefault();
    setMsg("");
    setError("");
    try {
      await api.adminUpdateWeights({
        skill: Number(weights.skill),
        semantic: Number(weights.semantic),
        experience: Number(weights.experience),
        education: Number(weights.education),
      });
      setMsg("Matching weights updated (applies to new computations).");
    } catch (err) {
      setError(err.message);
    }
  };

  const handleSaveRubric = async (e) => {
    e.preventDefault();
    setMsg("");
    setError("");
    try {
      await api.adminUpdateRubric({
        format: Number(rubric.format),
        keywords: Number(rubric.keywords),
        content: Number(rubric.content),
        completeness: Number(rubric.completeness),
      });
      setMsg("ATS rubric weights updated.");
    } catch (err) {
      setError(err.message);
    }
  };

  const handleCsvImport = async (e) => {
    e.preventDefault();
    if (!csvFile) return;
    setMsg("");
    setError("");
    try {
      const fd = new FormData();
      fd.append("file", csvFile);
      const res = await api.adminImportJobsCsv(fd);
      setMsg(`Imported ${res.imported_count} job(s) from CSV.`);
      setCsvFile(null);
      await loadAll();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-8 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <h1 className="text-2xl font-bold text-slate-900">Administrator Console</h1>
        <div className="flex flex-wrap gap-2">
          {[
            { id: "overview", label: "Users & Overview", icon: Users },
            { id: "taxonomy", label: "Skill Taxonomy", icon: Tags },
            { id: "settings", label: "Weights & CSV Import", icon: Sliders },
            { id: "logs", label: "Audit Logs", icon: Activity },
          ].map((t) => {
            const Icon = t.icon;
            return (
              <button
                key={t.id}
                type="button"
                onClick={() => setSubTab(t.id)}
                className={`inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold ${
                  subTab === t.id
                    ? "bg-blue-700 text-white"
                    : "bg-white border border-slate-300 text-slate-700 hover:bg-slate-50"
                }`}
              >
                <Icon className="w-3.5 h-3.5" />
                {t.label}
              </button>
            );
          })}
        </div>
      </div>

      {error && <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-red-800 text-sm">{error}</div>}
      {msg && <div className="p-3 rounded-lg bg-teal-50 border border-teal-200 text-teal-800 text-sm">{msg}</div>}

      {/* Stats */}
      {stats && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
          {[
            { label: "Total Users", val: stats.total_users },
            { label: "Analyzed Resumes", val: stats.completed_resumes },
            { label: "Active Jobs", val: stats.active_jobs },
            { label: "Taxonomy Skills", val: stats.taxonomy_skills },
          ].map((s) => (
            <div key={s.label} className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
              <div className="text-2xl font-bold text-slate-900">{s.val}</div>
              <div className="text-xs text-slate-500 mt-0.5">{s.label}</div>
            </div>
          ))}
        </div>
      )}

      {subTab === "overview" && (
        <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
          <table className="w-full text-left border-collapse text-sm">
            <thead>
              <tr className="navy-header text-white text-xs">
                <th className="py-3 px-4">ID</th>
                <th className="py-3 px-4">Name</th>
                <th className="py-3 px-4">Email</th>
                <th className="py-3 px-4">Role</th>
                <th className="py-3 px-4">Status</th>
                <th className="py-3 px-4 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {users.map((u) => (
                <tr key={u.user_id}>
                  <td className="py-3 px-4">{u.user_id}</td>
                  <td className="py-3 px-4 font-semibold">{u.full_name}</td>
                  <td className="py-3 px-4 text-slate-600">{u.email}</td>
                  <td className="py-3 px-4 text-xs font-semibold">{u.role}</td>
                  <td className="py-3 px-4">
                    <span
                      className={`px-2 py-0.5 rounded-full text-xs font-semibold ${
                        u.is_active ? "bg-emerald-100 text-emerald-800" : "bg-red-100 text-red-800"
                      }`}
                    >
                      {u.is_active ? "Active" : "Deactivated"}
                    </span>
                  </td>
                  <td className="py-3 px-4 text-right space-x-2">
                    <button
                      type="button"
                      onClick={() => handleToggleUser(u)}
                      className="px-2.5 py-1 rounded border border-slate-300 text-xs font-semibold hover:bg-slate-100"
                    >
                      {u.is_active ? "Deactivate" : "Activate"}
                    </button>
                    <button
                      type="button"
                      onClick={() => handleDeleteUser(u.user_id)}
                      className="p-1.5 rounded text-red-600 hover:bg-red-50"
                    >
                      <Trash2 className="w-4 h-4 inline" />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {subTab === "taxonomy" && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <form onSubmit={handleAddSkill} className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
              <h2 className="text-sm font-bold text-slate-900">Add Skill to Taxonomy</h2>
              <input
                required
                placeholder="Canonical Skill Name (e.g. Kubernetes)"
                value={newSkill.skill_name}
                onChange={(e) => setNewSkill({ ...newSkill, skill_name: e.target.value })}
                className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
              />
              <input
                required
                placeholder="Category (e.g. Cloud / DevOps)"
                value={newSkill.category}
                onChange={(e) => setNewSkill({ ...newSkill, category: e.target.value })}
                className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
              />
              <input
                placeholder="Comma-separated aliases (e.g. k8s)"
                value={newSkill.aliases}
                onChange={(e) => setNewSkill({ ...newSkill, aliases: e.target.value })}
                className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
              />
              <button type="submit" className="px-4 py-2 rounded-lg bg-blue-700 text-white text-xs font-semibold">
                Add Skill
              </button>
            </form>

            <form onSubmit={handleMergeSkills} className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
              <h2 className="text-sm font-bold text-slate-900 flex items-center gap-1.5">
                <GitMerge className="w-4 h-4 text-teal-600" />
                Merge Duplicate Skills
              </h2>
              <select
                required
                value={mergeSrc}
                onChange={(e) => setMergeSrc(e.target.value)}
                className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm bg-white"
              >
                <option value="">Select source skill (will become alias)...</option>
                {skills.map((s) => (
                  <option key={s.skill_id} value={s.skill_id}>
                    {s.skill_name} ({s.category})
                  </option>
                ))}
              </select>
              <select
                required
                value={mergeTgt}
                onChange={(e) => setMergeTgt(e.target.value)}
                className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm bg-white"
              >
                <option value="">Select target canonical skill...</option>
                {skills.map((s) => (
                  <option key={s.skill_id} value={s.skill_id}>
                    {s.skill_name} ({s.category})
                  </option>
                ))}
              </select>
              <button type="submit" className="px-4 py-2 rounded-lg bg-teal-600 text-white text-xs font-semibold">
                Merge Skills
              </button>
            </form>
          </div>

          <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
            <h2 className="text-sm font-bold text-slate-900 mb-3">Taxonomy Skills ({skills.length})</h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5 text-xs">
              {skills.map((s) => (
                <div key={s.skill_id} className="p-2.5 rounded-lg bg-slate-50 border border-slate-200">
                  <div className="font-bold text-slate-900">
                    {s.skill_name} <span className="text-slate-500 font-normal">({s.category})</span>
                  </div>
                  <div className="text-slate-500 truncate">Aliases: {s.aliases || "none"}</div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {subTab === "settings" && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <form onSubmit={handleSaveWeights} className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
            <h2 className="text-sm font-bold text-slate-900">Matching Weights (Sum = 1.0)</h2>
            {["skill", "semantic", "experience", "education"].map((k) => (
              <div key={k} className="flex items-center justify-between text-sm">
                <label className="capitalize font-medium text-slate-700">{k}</label>
                <input
                  type="number"
                  step="0.05"
                  min="0"
                  max="1"
                  value={weights[k]}
                  onChange={(e) => setWeights({ ...weights, [k]: e.target.value })}
                  className="w-24 px-2 py-1 border border-slate-300 rounded text-sm"
                />
              </div>
            ))}
            <button type="submit" className="w-full py-2 rounded-lg bg-blue-700 text-white text-xs font-semibold">
              Save Matching Weights
            </button>
          </form>

          <form onSubmit={handleSaveRubric} className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
            <h2 className="text-sm font-bold text-slate-900">ATS Rubric Weights (Sum = 100)</h2>
            {["format", "keywords", "content", "completeness"].map((k) => (
              <div key={k} className="flex items-center justify-between text-sm">
                <label className="capitalize font-medium text-slate-700">{k}</label>
                <input
                  type="number"
                  min="0"
                  max="100"
                  value={rubric[k]}
                  onChange={(e) => setRubric({ ...rubric, [k]: e.target.value })}
                  className="w-24 px-2 py-1 border border-slate-300 rounded text-sm"
                />
              </div>
            ))}
            <button type="submit" className="w-full py-2 rounded-lg bg-teal-600 text-white text-xs font-semibold">
              Save ATS Rubric
            </button>
          </form>

          <form onSubmit={handleCsvImport} className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm space-y-3">
            <h2 className="text-sm font-bold text-slate-900 flex items-center gap-1.5">
              <Upload className="w-4 h-4 text-blue-700" />
              Import Jobs via CSV
            </h2>
            <p className="text-xs text-slate-500">
              Columns: title, company, description, location, job_type, min_exp, education_req
            </p>
            <input
              type="file"
              accept=".csv"
              onChange={(e) => setCsvFile(e.target.files?.[0] || null)}
              className="text-xs"
            />
            <button type="submit" className="w-full py-2 rounded-lg bg-slate-800 text-white text-xs font-semibold">
              Upload CSV
            </button>
          </form>
        </div>
      )}

      {subTab === "logs" && (
        <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
          <table className="w-full text-left border-collapse text-xs">
            <thead>
              <tr className="navy-header text-white">
                <th className="py-2.5 px-4">Time</th>
                <th className="py-2.5 px-4">Action</th>
                <th className="py-2.5 px-4">User ID</th>
                <th className="py-2.5 px-4">Status</th>
                <th className="py-2.5 px-4">Resource / Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-200">
              {logs.map((l) => (
                <tr key={l.log_id}>
                  <td className="py-2.5 px-4 text-slate-500 whitespace-nowrap">
                    {new Date(l.created_at).toLocaleString()}
                  </td>
                  <td className="py-2.5 px-4 font-semibold text-slate-900">{l.action}</td>
                  <td className="py-2.5 px-4">{l.user_id ?? "-"}</td>
                  <td className="py-2.5 px-4">
                    <span
                      className={`px-2 py-0.5 rounded text-[11px] font-semibold ${
                        l.status === "SUCCESS" ? "bg-emerald-100 text-emerald-800" : "bg-red-100 text-red-800"
                      }`}
                    >
                      {l.status}
                    </span>
                  </td>
                  <td className="py-2.5 px-4 text-slate-600">{l.resource || l.details || "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
