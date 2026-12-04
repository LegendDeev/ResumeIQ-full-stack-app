import React, { useEffect, useState } from "react";
import { Bookmark, BookOpen, ChevronLeft, ChevronRight, Search, X, AlertCircle } from "lucide-react";
import { api } from "../api";

export default function JobMatchesPage({ selectedResumeId, onGoUpload }) {
  const [locationFilter, setLocationFilter] = useState("");
  const [jobTypeFilter, setJobTypeFilter] = useState("");
  const [maxExpFilter, setMaxExpFilter] = useState("");
  const [minScore, setMinScore] = useState(0);
  const [searchQuery, setSearchQuery] = useState("");
  const [page, setPage] = useState(1);

  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [detailJob, setDetailJob] = useState(null);

  const loadMatches = async () => {
    setLoading(true);
    setError("");
    try {
      const res = await api.getMatches({
        resume_id: selectedResumeId || undefined,
        location: locationFilter || undefined,
        job_type: jobTypeFilter || undefined,
        max_exp: maxExpFilter !== "" ? maxExpFilter : undefined,
        min_score: minScore,
        search: searchQuery || undefined,
        page,
        page_size: 10,
      });
      setData(res);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadMatches();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selectedResumeId, locationFilter, jobTypeFilter, maxExpFilter, minScore, page]);

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    setPage(1);
    loadMatches();
  };

  const handleBookmark = async (matchId) => {
    try {
      const res = await api.toggleBookmark(matchId);
      setData((prev) =>
        prev
          ? {
              ...prev,
              items: prev.items.map((it) =>
                it.match_id === matchId ? { ...it, is_bookmarked: res.is_bookmarked } : it
              ),
            }
          : prev
      );
    } catch (err) {
      setError(err.message);
    }
  };

  const barColor = (score, fitLabel) => {
    if (fitLabel === "Low fit") return "bg-red-600";
    if (score >= 80) return "bg-emerald-600";
    if (score >= 60) return "bg-amber-500";
    return "bg-orange-500";
  };

  const totalPages = data ? Math.max(1, Math.ceil(data.total / data.page_size)) : 1;

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-8">
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left Filters Sidebar matching Figure 6 */}
        <aside className="lg:col-span-3 bg-white rounded-xl border border-slate-200 p-5 shadow-sm h-fit space-y-4">
          <h2 className="text-base font-bold text-slate-900">Filters</h2>
          <form onSubmit={handleSearchSubmit} className="space-y-4">
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Search</label>
              <div className="relative">
                <Search className="w-4 h-4 text-slate-400 absolute left-2.5 top-2.5" />
                <input
                  type="text"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Title, company, keyword..."
                  className="w-full pl-8 pr-3 py-1.5 border border-slate-300 rounded-lg text-sm"
                />
              </div>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Location</label>
              <input
                type="text"
                value={locationFilter}
                onChange={(e) => { setPage(1); setLocationFilter(e.target.value); }}
                placeholder="Delhi NCR, Noida, Remote..."
                className="w-full px-3 py-1.5 border border-slate-300 rounded-lg text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Job type</label>
              <select
                value={jobTypeFilter}
                onChange={(e) => { setPage(1); setJobTypeFilter(e.target.value); }}
                className="w-full px-3 py-1.5 border border-slate-300 rounded-lg text-sm bg-white"
              >
                <option value="">All types</option>
                <option value="Full-time">Full-time</option>
                <option value="Internship">Internship</option>
                <option value="Part-time">Part-time</option>
                <option value="Contract">Contract</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-700 mb-1">Max required experience (yrs)</label>
              <input
                type="number"
                min="0"
                max="50"
                step="0.5"
                value={maxExpFilter}
                onChange={(e) => { setPage(1); setMaxExpFilter(e.target.value); }}
                placeholder="e.g. 2"
                className="w-full px-3 py-1.5 border border-slate-300 rounded-lg text-sm"
              />
            </div>
            <div>
              <div className="flex justify-between text-xs font-semibold text-slate-700 mb-1">
                <span>Min match score:</span>
                <span className="text-blue-700">{minScore}%</span>
              </div>
              <input
                type="range"
                min="0"
                max="100"
                value={minScore}
                onChange={(e) => { setPage(1); setMinScore(Number(e.target.value)); }}
                className="w-full accent-blue-700"
              />
            </div>
            <button
              type="submit"
              className="w-full py-2 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-800 text-xs font-semibold"
            >
              Apply Search
            </button>
          </form>
        </aside>

        {/* Ranked Matches List matching Figure 6 */}
        <section className="lg:col-span-9 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h1 className="text-xl font-bold text-slate-900">Top matches for you</h1>
              <p className="text-xs text-slate-500 mt-0.5">
                Green = skills you have &nbsp;•&nbsp; Red = skills to learn
              </p>
            </div>
            {data && (
              <span className="text-xs text-slate-500 font-medium">
                {data.total} matching job(s)
              </span>
            )}
          </div>

          {error && (
            <div className="p-6 rounded-xl bg-white border border-slate-200 text-center space-y-3">
              <p className="text-sm text-red-700">{error}</p>
              <button
                type="button"
                onClick={onGoUpload}
                className="px-4 py-2 rounded-lg bg-blue-700 text-white text-xs font-semibold"
              >
                Upload a Resume
              </button>
            </div>
          )}

          {loading && !error && (
            <div className="p-10 bg-white rounded-xl border border-slate-200 text-center text-sm text-slate-500">
              Computing ranked job recommendations...
            </div>
          )}

          {!loading && !error && data?.items?.length === 0 && (
            <div className="p-10 bg-white rounded-xl border border-slate-200 text-center text-sm text-slate-500">
              No active jobs match your current filter criteria.
            </div>
          )}

          {!loading &&
            !error &&
            data?.items?.map((job) => (
              <div
                key={job.job_id}
                className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm flex flex-col sm:flex-row sm:items-center justify-between gap-4"
              >
                <div className="space-y-2.5 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="text-base font-bold text-slate-900">{job.title}</h3>
                    <span
                      className={`px-2 py-0.5 rounded text-xs font-semibold ${
                        job.fit_label === "Excellent fit"
                          ? "bg-emerald-100 text-emerald-800"
                          : job.fit_label === "Good fit"
                          ? "bg-blue-100 text-blue-800"
                          : job.fit_label === "Low fit"
                          ? "bg-red-100 text-red-800"
                          : "bg-amber-100 text-amber-800"
                      }`}
                    >
                      {job.fit_label}
                    </span>
                    {job.skill_gap_warning && (
                      <span className="inline-flex items-center gap-1 text-xs text-red-700 font-medium">
                        <AlertCircle className="w-3.5 h-3.5" />
                        Skill gap warning
                      </span>
                    )}
                  </div>

                  <p className="text-xs text-slate-600">
                    {job.company} &nbsp;|&nbsp; {job.location} &nbsp;|&nbsp; {job.job_type} &nbsp;|&nbsp; Min exp:{" "}
                    {job.min_exp} yrs
                  </p>

                  {/* Match Progress Bar */}
                  <div className="flex items-center gap-3 max-w-md">
                    <div className="flex-1 h-2.5 rounded-full bg-slate-200 overflow-hidden">
                      <div
                        className={`h-full rounded-full ${barColor(job.score, job.fit_label)}`}
                        style={{ width: `${Math.min(100, Math.max(4, job.score))}%` }}
                      />
                    </div>
                    <span className="text-xs font-bold text-slate-800 whitespace-nowrap">
                      {job.score}% match
                    </span>
                  </div>

                  {/* Skill Chips: Green = matched, Red = missing */}
                  <div className="flex flex-wrap gap-1.5 pt-1">
                    {job.matched_skills.map((sk) => (
                      <span
                        key={`have-${sk}`}
                        className="px-2.5 py-0.5 rounded-md bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-medium"
                      >
                        {sk}
                      </span>
                    ))}
                    {job.missing_skills.map((sk) => (
                      <span
                        key={`miss-${sk}`}
                        className="px-2.5 py-0.5 rounded-md bg-red-50 border border-red-200 text-red-700 text-xs font-medium"
                      >
                        {sk}
                      </span>
                    ))}
                  </div>
                </div>

                <div className="flex sm:flex-col items-end justify-between gap-2 shrink-0">
                  <button
                    type="button"
                    onClick={() => handleBookmark(job.match_id)}
                    className={`p-2 rounded-lg border text-xs ${
                      job.is_bookmarked
                        ? "bg-amber-50 border-amber-300 text-amber-700"
                        : "bg-white border-slate-200 text-slate-500 hover:text-slate-800"
                    }`}
                    title={job.is_bookmarked ? "Bookmarked" : "Bookmark job"}
                  >
                    <Bookmark className="w-4 h-4" fill={job.is_bookmarked ? "currentColor" : "none"} />
                  </button>
                  <button
                    type="button"
                    onClick={() => setDetailJob(job)}
                    className="px-4 py-2 rounded-lg bg-blue-700 hover:bg-blue-800 text-white text-xs font-semibold whitespace-nowrap"
                  >
                    View Details
                  </button>
                </div>
              </div>
            ))}

          {/* Pagination (FR-6.5) */}
          {data && data.total > data.page_size && (
            <div className="flex items-center justify-between pt-2">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => p - 1)}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-300 bg-white text-xs font-semibold disabled:opacity-50"
              >
                <ChevronLeft className="w-4 h-4" />
                Previous
              </button>
              <span className="text-xs text-slate-600">
                Page {page} of {totalPages}
              </span>
              <button
                type="button"
                disabled={page >= totalPages}
                onClick={() => setPage((p) => p + 1)}
                className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-slate-300 bg-white text-xs font-semibold disabled:opacity-50"
              >
                Next
                <ChevronRight className="w-4 h-4" />
              </button>
            </div>
          )}
        </section>
      </div>

      {/* Job Match & Skill-Gap Breakdown Modal (FR-6.7, FR-7.1, FR-7.2) */}
      {detailJob && (
        <div className="fixed inset-0 bg-slate-900/50 z-50 flex items-center justify-center p-4">
          <div className="bg-white rounded-2xl max-w-2xl w-full max-h-[90vh] overflow-y-auto p-6 shadow-xl space-y-5">
            <div className="flex items-start justify-between gap-4">
              <div>
                <h3 className="text-xl font-bold text-slate-900">{detailJob.title}</h3>
                <p className="text-sm text-slate-600">
                  {detailJob.company} • {detailJob.location} • {detailJob.job_type}
                </p>
              </div>
              <button type="button" onClick={() => setDetailJob(null)} className="text-slate-400 hover:text-slate-700">
                <X className="w-5 h-5" />
              </button>
            </div>

            <p className="text-sm text-slate-700 leading-relaxed">{detailJob.description}</p>

            {/* Score Derivation Breakdown (FR-6.7) */}
            <div className="bg-slate-50 rounded-xl p-4 border border-slate-200">
              <h4 className="text-xs font-bold uppercase tracking-wider text-slate-600 mb-3">
                Match Score Derivation ({detailJob.score}% — {detailJob.fit_label})
              </h4>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-center">
                <div className="bg-white p-2.5 rounded-lg border border-slate-200">
                  <div className="text-lg font-bold text-blue-700">
                    {Math.round((detailJob.components.skill || 0) * 100)}%
                  </div>
                  <div className="text-[11px] text-slate-500">Skill Match (45%)</div>
                </div>
                <div className="bg-white p-2.5 rounded-lg border border-slate-200">
                  <div className="text-lg font-bold text-teal-700">
                    {Math.round((detailJob.components.semantic || 0) * 100)}%
                  </div>
                  <div className="text-[11px] text-slate-500">Semantic (30%)</div>
                </div>
                <div className="bg-white p-2.5 rounded-lg border border-slate-200">
                  <div className="text-lg font-bold text-amber-600">
                    {Math.round((detailJob.components.experience || 0) * 100)}%
                  </div>
                  <div className="text-[11px] text-slate-500">Experience (15%)</div>
                </div>
                <div className="bg-white p-2.5 rounded-lg border border-slate-200">
                  <div className="text-lg font-bold text-indigo-700">
                    {Math.round((detailJob.components.education || 0) * 100)}%
                  </div>
                  <div className="text-[11px] text-slate-500">Education (10%)</div>
                </div>
              </div>
            </div>

            {/* Skill Gap & Learning Recommendations (FR-7.1, FR-7.2) */}
            <div>
              <h4 className="text-sm font-bold text-slate-900 flex items-center gap-2 mb-3">
                <BookOpen className="w-4 h-4 text-teal-600" />
                Skill-Gap Report (Ordered by Importance)
              </h4>
              {detailJob.skill_gap_details.length === 0 ? (
                <p className="text-sm text-emerald-700">
                  No missing skills! Your resume covers all listed skills for this opening.
                </p>
              ) : (
                <div className="space-y-2.5">
                  {detailJob.skill_gap_details.map((gap) => (
                    <div key={gap.skill_name} className="p-3 rounded-lg bg-red-50/60 border border-red-200">
                      <div className="flex items-center justify-between">
                        <span className="text-sm font-bold text-red-900">{gap.skill_name}</span>
                        <span className="text-xs font-semibold px-2 py-0.5 rounded bg-white border border-red-200 text-red-700">
                          {gap.is_mandatory ? "Mandatory (weight 2.0)" : "Optional (weight 1.0)"}
                        </span>
                      </div>
                      <ul className="mt-1.5 text-xs text-slate-700 space-y-0.5">
                        {gap.learning_resources.map((res, i) => (
                          <li key={i}>• {res}</li>
                        ))}
                      </ul>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
