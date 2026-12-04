import React, { useEffect, useState } from "react";
import { Plus, Sparkles, Star, Trash2, Users, X, Lock } from "lucide-react";
import { api } from "../api";

export default function RecruiterPage({ user }) {
  const [jobs, setJobs] = useState([]);
  const [selectedJobId, setSelectedJobId] = useState(null);
  const [candidates, setCandidates] = useState([]);
  const [minScore, setMinScore] = useState(0);
  const [skillFilter, setSkillFilter] = useState("");
  const [minExp, setMinExp] = useState(0);

  const [showCreate, setShowCreate] = useState(false);
  const [title, setTitle] = useState("");
  const [company, setCompany] = useState(user?.company || "");
  const [location, setLocation] = useState("Delhi NCR");
  const [jobType, setJobType] = useState("Full-time");
  const [jobMinExp, setJobMinExp] = useState(1);
  const [eduReq, setEduReq] = useState("B.Tech");
  const [description, setDescription] = useState("");
  const [skillsList, setSkillsList] = useState([]);
  const [customSkill, setCustomSkill] = useState("");

  const [error, setError] = useState("");
  const [loadingCandidates, setLoadingCandidates] = useState(false);

  const loadJobs = async () => {
    try {
      const list = await api.listJobs(true);
      setJobs(list);
      if (list.length > 0 && !selectedJobId) {
        setSelectedJobId(list[0].job_id);
      }
    } catch (err) {
      setError(err.message);
    }
  };

  useEffect(() => {
    loadJobs();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const loadCandidates = async () => {
    if (!selectedJobId) return;
    setLoadingCandidates(true);
    try {
      const res = await api.getRankedCandidates(selectedJobId, {
        min_score: minScore,
        min_exp: minExp,
        skill: skillFilter || undefined,
      });
      setCandidates(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoadingCandidates(false);
    }
  };

  useEffect(() => {
    loadCandidates();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedJobId, minScore, minExp, skillFilter]);

  const handleAutoExtract = async () => {
    if (!description.trim()) return;
    try {
      const res = await api.extractJobSkills(description);
      setSkillsList(
        res.suggested_skills.map((s) => ({
          skill_name: s.skill_name,
          is_mandatory: true,
        }))
      );
    } catch (err) {
      setError(err.message);
    }
  };

  const handleAddCustomSkill = () => {
    const clean = customSkill.trim();
    if (!clean) return;
    if (!skillsList.some((s) => s.skill_name.toLowerCase() === clean.toLowerCase())) {
      setSkillsList([...skillsList, { skill_name: clean, is_mandatory: true }]);
    }
    setCustomSkill("");
  };

  const handleCreateJob = async (e) => {
    e.preventDefault();
    setError("");
    try {
      const created = await api.createJob({
        title,
        company,
        location,
        job_type: jobType,
        min_exp: Number(jobMinExp),
        education_req: eduReq,
        description,
        skills: skillsList,
      });
      setShowCreate(false);
      setTitle("");
      setDescription("");
      setSkillsList([]);
      await loadJobs();
      setSelectedJobId(created.job_id);
    } catch (err) {
      setError(err.message);
    }
  };

  const handleDeleteJob = async (id) => {
    try {
      await api.deleteJob(id);
      if (selectedJobId === id) setSelectedJobId(null);
      await loadJobs();
    } catch (err) {
      setError(err.message);
    }
  };

  const handleShortlist = async (resumeId) => {
    try {
      const res = await api.toggleShortlist(selectedJobId, resumeId);
      setCandidates((prev) =>
        prev.map((c) => (c.resume_id === resumeId ? { ...c, is_shortlisted: res.is_shortlisted } : c))
      );
    } catch (err) {
      setError(err.message);
    }
  };

  const selectedJob = jobs.find((j) => j.job_id === selectedJobId);

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-8 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            Ranked Candidates {selectedJob ? `— ${selectedJob.title}` : ""}
          </h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Only candidates who explicitly opted in appear here; contact details require explicit sharing consent.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowCreate(true)}
          className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-lg bg-teal-600 hover:bg-teal-700 text-white text-sm font-semibold"
        >
          <Plus className="w-4 h-4" />
          Post New Job
        </button>
      </div>

      {error && (
        <div role="alert" className="p-3 rounded-lg bg-red-50 border border-red-200 text-red-800 text-sm">
          {error}
        </div>
      )}

      {/* Posted Jobs Selector */}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm">
        <div className="flex items-center justify-between mb-3">
          <h2 className="text-sm font-bold text-slate-800">Your Posted Jobs ({jobs.length})</h2>
        </div>
        <div className="flex flex-wrap gap-2">
          {jobs.map((j) => (
            <div
              key={j.job_id}
              className={`flex items-center gap-2 px-3 py-2 rounded-lg border text-xs font-semibold cursor-pointer ${
                selectedJobId === j.job_id
                  ? "bg-blue-700 text-white border-blue-700"
                  : "bg-slate-50 text-slate-700 border-slate-200 hover:bg-slate-100"
              }`}
              onClick={() => setSelectedJobId(j.job_id)}
            >
              <span>
                {j.title} ({j.location})
              </span>
              <button
                type="button"
                onClick={(e) => {
                  e.stopPropagation();
                  handleDeleteJob(j.job_id);
                }}
                title="Delete job"
                className="opacity-70 hover:opacity-100"
              >
                <Trash2 className="w-3.5 h-3.5" />
              </button>
            </div>
          ))}
        </div>
      </div>

      {/* Candidate Filters */}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-wrap items-center gap-4">
        <div className="flex items-center gap-2 text-xs">
          <span className="font-semibold text-slate-700">Min Match %:</span>
          <input
            type="number"
            min="0"
            max="100"
            value={minScore}
            onChange={(e) => setMinScore(Number(e.target.value))}
            className="w-20 px-2 py-1 border border-slate-300 rounded"
          />
        </div>
        <div className="flex items-center gap-2 text-xs">
          <span className="font-semibold text-slate-700">Min Exp (yrs):</span>
          <input
            type="number"
            min="0"
            max="50"
            step="0.5"
            value={minExp}
            onChange={(e) => setMinExp(Number(e.target.value))}
            className="w-20 px-2 py-1 border border-slate-300 rounded"
          />
        </div>
        <div className="flex items-center gap-2 text-xs">
          <span className="font-semibold text-slate-700">Skill Filter:</span>
          <input
            type="text"
            value={skillFilter}
            onChange={(e) => setSkillFilter(e.target.value)}
            placeholder="e.g. Python"
            className="w-40 px-2.5 py-1 border border-slate-300 rounded"
          />
        </div>
      </div>

      {/* Ranked Candidates Table matching Figure 7 */}
      <div className="bg-white rounded-xl border border-slate-200 shadow-sm overflow-x-auto">
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="navy-header text-white text-xs">
              <th className="py-3 px-4">Rank</th>
              <th className="py-3 px-4">Candidate</th>
              <th className="py-3 px-4">Experience</th>
              <th className="py-3 px-4">Top skills</th>
              <th className="py-3 px-4">Match</th>
              <th className="py-3 px-4 text-right">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200 text-sm">
            {loadingCandidates ? (
              <tr>
                <td colSpan={6} className="py-8 text-center text-slate-500">
                  Loading ranked candidates...
                </td>
              </tr>
            ) : candidates.length === 0 ? (
              <tr>
                <td colSpan={6} className="py-8 text-center text-slate-500">
                  <Users className="w-6 h-6 mx-auto mb-2 text-slate-400" />
                  No opted-in candidates match the selected job and filters yet.
                </td>
              </tr>
            ) : (
              candidates.map((c, idx) => (
                <tr key={c.resume_id} className="hover:bg-slate-50">
                  <td className="py-3.5 px-4 font-bold text-slate-800">{idx + 1}</td>
                  <td className="py-3.5 px-4">
                    <div className="font-semibold text-slate-900 flex items-center gap-1.5">
                      {c.candidate_label}
                      {!c.contact_visible && (
                        <Lock className="w-3.5 h-3.5 text-slate-400" title="Contact details hidden (no consent)" />
                      )}
                    </div>
                    {c.contact_visible && c.email && (
                      <div className="text-xs text-slate-500">{c.email}</div>
                    )}
                  </td>
                  <td className="py-3.5 px-4 text-slate-700">{c.experience_years} yrs</td>
                  <td className="py-3.5 px-4 text-slate-700 text-xs">
                    {c.top_skills.join(", ") || "-"}
                  </td>
                  <td className="py-3.5 px-4">
                    <div className="flex items-center gap-2 min-w-[130px]">
                      <div className="flex-1 h-2 bg-slate-200 rounded-full overflow-hidden">
                        <div
                          className={`h-full rounded-full ${
                            c.match_score >= 80
                              ? "bg-emerald-600"
                              : c.match_score >= 60
                              ? "bg-amber-500"
                              : "bg-red-500"
                          }`}
                          style={{ width: `${c.match_score}%` }}
                        />
                      </div>
                      <span className="text-xs font-bold text-slate-800">{c.match_score}%</span>
                    </div>
                  </td>
                  <td className="py-3.5 px-4 text-right">
                    <button
                      type="button"
                      onClick={() => handleShortlist(c.resume_id)}
                      className={`inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-semibold ${
                        c.is_shortlisted
                          ? "bg-emerald-600 text-white"
                          : "bg-blue-700 hover:bg-blue-800 text-white"
                      }`}
                    >
                      <Star className="w-3.5 h-3.5" fill={c.is_shortlisted ? "currentColor" : "none"} />
                      {c.is_shortlisted ? "Shortlisted" : "Shortlist"}
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {/* Post New Job Modal (UC-07, FR-5.1, FR-5.3) */}
      {showCreate && (
        <div className="fixed inset-0 bg-slate-900/50 z-50 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-2xl w-full max-h-[90vh] overflow-y-auto p-6 shadow-xl">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-bold text-slate-900">Post New Job</h3>
              <button type="button" onClick={() => setShowCreate(false)} className="text-slate-400 hover:text-slate-700">
                <X className="w-5 h-5" />
              </button>
            </div>
            <form onSubmit={handleCreateJob} className="space-y-4">
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Job Title</label>
                  <input
                    required
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    placeholder="Junior Data Scientist"
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Company</label>
                  <input
                    required
                    value={company}
                    onChange={(e) => setCompany(e.target.value)}
                    placeholder="InsightLabs"
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Location</label>
                  <input
                    required
                    value={location}
                    onChange={(e) => setLocation(e.target.value)}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Job Type</label>
                  <select
                    value={jobType}
                    onChange={(e) => setJobType(e.target.value)}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm bg-white"
                  >
                    <option>Full-time</option>
                    <option>Internship</option>
                    <option>Part-time</option>
                    <option>Contract</option>
                  </select>
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Min Experience (years)</label>
                  <input
                    type="number"
                    min="0"
                    max="50"
                    step="0.5"
                    value={jobMinExp}
                    onChange={(e) => setJobMinExp(e.target.value)}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-700 mb-1">Education Requirement</label>
                  <select
                    value={eduReq}
                    onChange={(e) => setEduReq(e.target.value)}
                    className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm bg-white"
                  >
                    <option value="Any">Any</option>
                    <option value="Diploma">Diploma</option>
                    <option value="B.Tech">Bachelor / B.Tech</option>
                    <option value="Master">Master / M.Tech</option>
                    <option value="PhD">PhD</option>
                  </select>
                </div>
              </div>

              <div>
                <div className="flex items-center justify-between mb-1">
                  <label className="block text-xs font-semibold text-slate-700">Job Description</label>
                  <button
                    type="button"
                    onClick={handleAutoExtract}
                    className="inline-flex items-center gap-1 text-xs font-semibold text-teal-700 hover:text-teal-800"
                  >
                    <Sparkles className="w-3.5 h-3.5" />
                    Auto-extract skills (NLP)
                  </button>
                </div>
                <textarea
                  required
                  rows={4}
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Describe responsibilities and required technologies..."
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Required Skills (click badge to toggle Mandatory / Optional)
                </label>
                <div className="flex flex-wrap gap-1.5 mb-2">
                  {skillsList.map((sk, idx) => (
                    <span
                      key={sk.skill_name}
                      onClick={() =>
                        setSkillsList((prev) =>
                          prev.map((item, i) =>
                            i === idx ? { ...item, is_mandatory: !item.is_mandatory } : item
                          )
                        )
                      }
                      className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-medium cursor-pointer border ${
                        sk.is_mandatory
                          ? "bg-blue-50 border-blue-300 text-blue-800"
                          : "bg-slate-100 border-slate-300 text-slate-700"
                      }`}
                    >
                      {sk.skill_name} ({sk.is_mandatory ? "Mandatory" : "Optional"})
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          setSkillsList((prev) => prev.filter((_, i) => i !== idx));
                        }}
                        className="ml-1 text-slate-500 hover:text-red-600"
                      >
                        ×
                      </button>
                    </span>
                  ))}
                </div>
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={customSkill}
                    onChange={(e) => setCustomSkill(e.target.value)}
                    placeholder="Add skill e.g. Python"
                    className="flex-1 px-3 py-1.5 border border-slate-300 rounded-lg text-sm"
                  />
                  <button
                    type="button"
                    onClick={handleAddCustomSkill}
                    className="px-3 py-1.5 rounded-lg bg-slate-200 hover:bg-slate-300 text-xs font-semibold"
                  >
                    Add Skill
                  </button>
                </div>
              </div>

              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setShowCreate(false)}
                  className="px-4 py-2 rounded-lg border border-slate-300 text-xs font-semibold"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  className="px-5 py-2 rounded-lg bg-blue-700 hover:bg-blue-800 text-white text-xs font-semibold"
                >
                  Publish Job
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
