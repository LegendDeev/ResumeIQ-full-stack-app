import React, { useState } from "react";
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  BarElement,
  ArcElement,
  Tooltip,
  Legend,
} from "chart.js";
import { Bar, Doughnut } from "react-chartjs-2";
import { Download, Edit3, AlertTriangle, Lightbulb, Briefcase, Upload, X } from "lucide-react";
import { api } from "../api";

ChartJS.register(CategoryScale, LinearScale, BarElement, ArcElement, Tooltip, Legend);

export default function AnalysisDashboard({
  analysis,
  resumes,
  selectedResumeId,
  onSelectResume,
  onAnalysisUpdated,
  onGoUpload,
  onGoMatches,
}) {
  const [editing, setEditing] = useState(false);
  const [editName, setEditName] = useState("");
  const [editEmail, setEditEmail] = useState("");
  const [editExp, setEditExp] = useState(0);
  const [editSkills, setEditSkills] = useState("");
  const [saving, setSaving] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [error, setError] = useState("");

  if (!analysis) {
    return (
      <div className="max-w-4xl mx-auto px-4 py-16 text-center">
        <div className="bg-white rounded-2xl border border-slate-200 p-10 shadow-sm">
          <h2 className="text-xl font-bold text-slate-900">No Resume Analyzed Yet</h2>
          <p className="text-sm text-slate-600 mt-2 mb-6">
            Upload your PDF or DOCX resume to see your ATS score, skill coverage, and ranked job matches.
          </p>
          <button
            type="button"
            onClick={onGoUpload}
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-blue-700 hover:bg-blue-800 text-white text-sm font-semibold"
          >
            <Upload className="w-4 h-4" />
            Upload Resume
          </button>
        </div>
      </div>
    );
  }

  const openEditModal = () => {
    setEditName(analysis.profile.name || "");
    setEditEmail(analysis.profile.email || "");
    setEditExp(analysis.profile.experience_years || 0);
    setEditSkills((analysis.profile.skills || []).join(", "));
    setEditing(true);
  };

  const handleSaveProfile = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError("");
    try {
      const updated = await api.updateProfile(analysis.resume_id, {
        name: editName,
        email: editEmail,
        experience_years: Number(editExp),
        skills: editSkills
          .split(",")
          .map((s) => s.trim())
          .filter(Boolean),
      });
      onAnalysisUpdated(updated);
      setEditing(false);
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  const handleDownloadPdf = async () => {
    setDownloading(true);
    setError("");
    try {
      const blob = await api.downloadPdfReport(analysis.resume_id);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${analysis.file_name.replace(/\.[^.]+$/, "")}_ResumeIQ_Report.pdf`;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err.message);
    } finally {
      setDownloading(false);
    }
  };

  const scoreColor =
    analysis.ats_score >= 75 ? "#16a34a" : analysis.ats_score >= 50 ? "#d97706" : "#dc2626";

  const gaugeData = {
    labels: ["Score", "Remaining"],
    datasets: [
      {
        data: [analysis.ats_score, Math.max(0, 100 - analysis.ats_score)],
        backgroundColor: [scoreColor, "#e2e8f0"],
        borderWidth: 0,
        circumference: 180,
        rotation: 270,
        cutout: "75%",
      },
    ],
  };

  const coverageEntries = Object.entries(analysis.skill_coverage || {});
  const barData = {
    labels: coverageEntries.length ? coverageEntries.map(([k]) => k) : ["No skills"],
    datasets: [
      {
        label: "Skills Count",
        data: coverageEntries.length ? coverageEntries.map(([, v]) => v) : [0],
        backgroundColor: ["#1e3a5f", "#6366f1", "#0d9488", "#ea580c", "#64748b", "#0284c7"],
        borderRadius: 6,
      },
    ],
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 py-8 space-y-6">
      {/* Header Row matching Figure 5 */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl sm:text-2xl font-bold text-slate-900">
            Resume Analysis — {analysis.file_name}
          </h1>
          <p className="text-xs text-slate-500 mt-0.5">
            Target Role: {analysis.target_role || "General"} • Uploaded{" "}
            {new Date(analysis.uploaded_at).toLocaleString()}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {resumes.length > 1 && (
            <select
              aria-label="Select resume version"
              value={selectedResumeId || analysis.resume_id}
              onChange={(e) => onSelectResume(Number(e.target.value))}
              className="px-3 py-2 rounded-lg border border-slate-300 bg-white text-xs font-medium text-slate-700"
            >
              {resumes.map((r) => (
                <option key={r.resume_id} value={r.resume_id}>
                  {r.file_name} (ATS {r.ats_score_display ?? "-"})
                </option>
              ))}
            </select>
          )}
          <button
            type="button"
            onClick={openEditModal}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 text-slate-700 text-xs font-semibold"
          >
            <Edit3 className="w-3.5 h-3.5" />
            Edit Profile
          </button>
          <button
            type="button"
            onClick={handleDownloadPdf}
            disabled={downloading}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-teal-600 hover:bg-teal-700 text-white text-xs font-semibold disabled:opacity-60"
          >
            <Download className="w-3.5 h-3.5" />
            {downloading ? "Generating..." : "Download PDF Report"}
          </button>
          <button
            type="button"
            onClick={onGoMatches}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-blue-700 hover:bg-blue-800 text-white text-xs font-semibold"
          >
            <Briefcase className="w-3.5 h-3.5" />
            View Job Matches
          </button>
        </div>
      </div>

      {error && (
        <div role="alert" className="p-3 rounded-lg bg-red-50 border border-red-200 text-red-800 text-sm">
          {error}
        </div>
      )}

      {/* 3-Card Dashboard Row matching Figure 5 */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Card 1: ATS Score Gauge */}
        <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm flex flex-col items-center">
          <h2 className="text-sm font-bold text-slate-800 mb-3 self-start">ATS Score</h2>
          <div className="relative w-52 h-32">
            <Doughnut
              data={gaugeData}
              options={{
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { display: false }, tooltip: { enabled: false } },
              }}
            />
            <div className="absolute inset-0 flex flex-col items-center justify-end pb-2">
              <span className="text-3xl font-extrabold" style={{ color: scoreColor }}>
                {analysis.ats_score}
              </span>
              <span className="text-xs text-slate-500">
                out of 100 ({analysis.ats_label})
              </span>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-x-6 gap-y-2 mt-5 w-full text-xs text-slate-600 border-t border-slate-100 pt-4">
            <div className="flex justify-between">
              <span>Format</span>
              <span className="font-semibold text-slate-900">{analysis.breakdown.format}%</span>
            </div>
            <div className="flex justify-between">
              <span>Keywords</span>
              <span className="font-semibold text-slate-900">{analysis.breakdown.keywords}%</span>
            </div>
            <div className="flex justify-between">
              <span>Content</span>
              <span className="font-semibold text-slate-900">{analysis.breakdown.content}%</span>
            </div>
            <div className="flex justify-between">
              <span>Completeness</span>
              <span className="font-semibold text-slate-900">{analysis.breakdown.completeness}%</span>
            </div>
          </div>
        </div>

        {/* Card 2: Skill Coverage by Category (Chart.js) */}
        <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm">
          <h2 className="text-sm font-bold text-slate-800 mb-3">Skill Coverage by Category</h2>
          <div className="h-56">
            <Bar
              data={barData}
              options={{
                indexAxis: "y",
                responsive: true,
                maintainAspectRatio: false,
                plugins: { legend: { display: false } },
                scales: {
                  x: { beginAtZero: true, ticks: { stepSize: 1 } },
                },
              }}
            />
          </div>
        </div>

        {/* Card 3: Extracted Profile */}
        <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-2.5">
          <h2 className="text-sm font-bold text-slate-800 mb-2">Extracted Profile</h2>
          <p className="text-xs text-slate-700">
            <span className="font-semibold">Name:</span> {analysis.profile.name || "Not detected"}
          </p>
          <p className="text-xs text-slate-700">
            <span className="font-semibold">Email:</span> {analysis.profile.email || "Not detected"}
          </p>
          <p className="text-xs text-slate-700">
            <span className="font-semibold">Education:</span>{" "}
            {analysis.profile.education?.length
              ? analysis.profile.education.map((e) => e.degree).join("; ")
              : "Not detected"}
          </p>
          <p className="text-xs text-slate-700">
            <span className="font-semibold">Experience:</span> {analysis.profile.experience_years} years
          </p>
          <p className="text-xs text-slate-700">
            <span className="font-semibold">Skills found:</span> {(analysis.profile.skills || []).length}
          </p>
          <div className="flex flex-wrap gap-1.5 pt-2">
            {(analysis.profile.skills || []).map((sk) => (
              <span
                key={sk}
                className="px-2.5 py-0.5 rounded-full bg-emerald-50 border border-emerald-200 text-emerald-800 text-xs font-medium"
              >
                {sk}
              </span>
            ))}
          </div>
        </div>
      </div>

      {/* Improvement Suggestions & Formatting Warnings matching Figure 5 */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-xl border border-amber-200 p-6 shadow-sm">
          <h2 className="text-sm font-bold text-amber-800 flex items-center gap-2 mb-3">
            <Lightbulb className="w-4 h-4" />
            Improvement Suggestions
          </h2>
          {analysis.suggestions?.length ? (
            <ul className="space-y-2.5 text-sm text-slate-700">
              {analysis.suggestions.map((s, idx) => (
                <li key={idx} className="flex items-start gap-2.5">
                  <span className="w-2 h-2 rounded-full bg-amber-500 mt-2 shrink-0" />
                  <span>{s}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-emerald-700">Great job! Your resume satisfies all core ATS guidelines.</p>
          )}
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-4">
          <div>
            <h2 className="text-sm font-bold text-slate-800 flex items-center gap-2 mb-2">
              <AlertTriangle className="w-4 h-4 text-amber-600" />
              ATS Formatting & Target Keyword Checks
            </h2>
            {analysis.formatting_issues?.length ? (
              <ul className="space-y-1.5 text-xs text-red-700">
                {analysis.formatting_issues.map((issue, idx) => (
                  <li key={idx}>• {issue}</li>
                ))}
              </ul>
            ) : (
              <p className="text-xs text-emerald-700">No ATS-unfriendly formatting issues detected.</p>
            )}
          </div>

          {analysis.missing_target_keywords?.length > 0 && (
            <div className="pt-2 border-t border-slate-100">
              <p className="text-xs font-semibold text-slate-700 mb-2">
                Missing Keywords for {analysis.target_role}:
              </p>
              <div className="flex flex-wrap gap-1.5">
                {analysis.missing_target_keywords.map((kw) => (
                  <span
                    key={kw}
                    className="px-2.5 py-0.5 rounded-full bg-red-50 border border-red-200 text-red-700 text-xs font-medium"
                  >
                    {kw}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Edit Extracted Profile Modal (FR-3.8) */}
      {editing && (
        <div className="fixed inset-0 bg-slate-900/50 z-50 flex items-center justify-center p-4">
          <div className="bg-white rounded-xl max-w-lg w-full p-6 shadow-xl">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-bold text-slate-900">Edit Extracted Profile</h3>
              <button type="button" onClick={() => setEditing(false)} className="text-slate-400 hover:text-slate-600">
                <X className="w-5 h-5" />
              </button>
            </div>
            <form onSubmit={handleSaveProfile} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Full Name</label>
                <input
                  type="text"
                  value={editName}
                  onChange={(e) => setEditName(e.target.value)}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Email</label>
                <input
                  type="email"
                  value={editEmail}
                  onChange={(e) => setEditEmail(e.target.value)}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Total Years of Experience</label>
                <input
                  type="number"
                  step="0.5"
                  min="0"
                  max="50"
                  value={editExp}
                  onChange={(e) => setEditExp(e.target.value)}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                />
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Skills (comma-separated)
                </label>
                <textarea
                  rows={3}
                  value={editSkills}
                  onChange={(e) => setEditSkills(e.target.value)}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                />
              </div>
              <div className="flex justify-end gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setEditing(false)}
                  className="px-4 py-2 rounded-lg border border-slate-300 text-xs font-semibold text-slate-700"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={saving}
                  className="px-4 py-2 rounded-lg bg-blue-700 hover:bg-blue-800 text-white text-xs font-semibold"
                >
                  {saving ? "Re-scoring..." : "Save & Re-score"}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
