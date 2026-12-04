import React, { useRef, useState } from "react";
import { UploadCloud, FileText, Trash2, ArrowRight, Loader2 } from "lucide-react";
import { api } from "../api";

const TARGET_ROLES = [
  "",
  "Data Scientist",
  "ML Engineer",
  "Data Analyst",
  "Backend Developer",
  "Full Stack Developer",
  "Frontend Developer",
  "DevOps Engineer",
];

const EXP_LEVELS = [
  "Fresher (0-1 yrs)",
  "Junior (1-3 yrs)",
  "Mid-level (3-5 yrs)",
  "Senior (5+ yrs)",
];

export default function UploadPage({ resumes, onUploaded, onSelectResume, onDeleted }) {
  const [selectedFile, setSelectedFile] = useState(null);
  const [targetRole, setTargetRole] = useState("Data Scientist");
  const [expLevel, setExpLevel] = useState("Fresher (0-1 yrs)");
  const [preferredLocation, setPreferredLocation] = useState("Delhi NCR");
  const [dragging, setDragging] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");
  const inputRef = useRef(null);

  const handleFilePick = (file) => {
    setError("");
    if (!file) return;
    const lower = file.name.toLowerCase();
    if (!lower.endsWith(".pdf") && !lower.endsWith(".docx")) {
      setError("Unsupported file type. Please choose a PDF or DOCX file.");
      return;
    }
    if (file.size > 5 * 1024 * 1024) {
      setError("File exceeds the 5 MB limit. Please upload a smaller resume.");
      return;
    }
    if (file.size === 0) {
      setError("Selected file is empty (0 bytes).");
      return;
    }
    setSelectedFile(file);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!selectedFile) {
      setError("Please select or drop a PDF/DOCX resume file first.");
      return;
    }
    setError("");
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append("file", selectedFile);
      if (targetRole) fd.append("target_role", targetRole);
      if (expLevel) fd.append("experience_level", expLevel);
      if (preferredLocation) fd.append("preferred_location", preferredLocation);

      const created = await api.uploadResume(fd);
      setSelectedFile(null);
      onUploaded(created.resume_id);
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
    }
  };

  const handleDelete = async (id) => {
    try {
      await api.deleteResume(id);
      onDeleted(id);
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="max-w-6xl mx-auto px-4 sm:px-6 py-8 space-y-8">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Upload your resume</h1>
        <p className="text-sm text-slate-600 mt-1">
          Get an instant ATS score, skill extraction, improvement suggestions, and ranked job matches.
        </p>
      </div>

      {error && (
        <div role="alert" className="p-3.5 rounded-lg bg-red-50 border border-red-200 text-red-800 text-sm">
          {error}
        </div>
      )}

      <form onSubmit={handleSubmit} className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Drop Zone matching Figure 4 */}
        <div className="lg:col-span-7 bg-white rounded-xl border border-slate-200 p-6 shadow-sm">
          <div
            onDragOver={(e) => { e.preventDefault(); setDragging(true); }}
            onDragLeave={() => setDragging(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragging(false);
              handleFilePick(e.dataTransfer.files?.[0]);
            }}
            className={`border-2 border-dashed rounded-xl p-10 text-center transition-colors ${
              dragging ? "border-blue-500 bg-blue-50" : "border-slate-300 bg-slate-50"
            }`}
          >
            <div className="mx-auto w-14 h-14 rounded-full bg-blue-100 text-blue-700 flex items-center justify-center mb-4">
              <UploadCloud className="w-7 h-7" />
            </div>
            <p className="text-base font-semibold text-slate-800">
              {selectedFile ? selectedFile.name : "Drag & drop your resume here"}
            </p>
            <p className="text-xs text-slate-500 mt-1.5">
              Supported: PDF, DOCX &nbsp;|&nbsp; Max size: 5 MB
              {selectedFile && ` • Selected (${(selectedFile.size / 1024).toFixed(1)} KB)`}
            </p>
            <input
              ref={inputRef}
              type="file"
              accept=".pdf,.docx"
              className="hidden"
              onChange={(e) => handleFilePick(e.target.files?.[0])}
            />
            <div className="mt-5 flex justify-center gap-3">
              <button
                type="button"
                onClick={() => inputRef.current?.click()}
                className="px-5 py-2 rounded-lg bg-blue-700 hover:bg-blue-800 text-white text-sm font-semibold focus:outline-none focus:ring-2 focus:ring-blue-500"
              >
                Browse Files
              </button>
              {selectedFile && (
                <button
                  type="submit"
                  disabled={uploading}
                  className="px-5 py-2 rounded-lg bg-teal-600 hover:bg-teal-700 text-white text-sm font-semibold inline-flex items-center gap-2 disabled:opacity-60"
                >
                  {uploading ? (
                    <>
                      <Loader2 className="w-4 h-4 animate-spin" />
                      Analyzing Resume...
                    </>
                  ) : (
                    <>
                      Analyze Resume
                      <ArrowRight className="w-4 h-4" />
                    </>
                  )}
                </button>
              )}
            </div>
          </div>
        </div>

        {/* Optional Metadata matching Figure 4 */}
        <div className="lg:col-span-5 bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-4">
          <div>
            <label htmlFor="target-role" className="block text-sm font-medium text-slate-700 mb-1">
              Target job role
            </label>
            <select
              id="target-role"
              value={targetRole}
              onChange={(e) => setTargetRole(e.target.value)}
              className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm bg-white focus:outline-none focus:ring-2 focus:ring-blue-600"
            >
              {TARGET_ROLES.map((r) => (
                <option key={r || "none"} value={r}>
                  {r || "Any role (general analysis)"}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="exp-level" className="block text-sm font-medium text-slate-700 mb-1">
              Experience level
            </label>
            <select
              id="exp-level"
              value={expLevel}
              onChange={(e) => setExpLevel(e.target.value)}
              className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm bg-white focus:outline-none focus:ring-2 focus:ring-blue-600"
            >
              {EXP_LEVELS.map((lvl) => (
                <option key={lvl} value={lvl}>
                  {lvl}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label htmlFor="pref-loc" className="block text-sm font-medium text-slate-700 mb-1">
              Preferred location
            </label>
            <input
              id="pref-loc"
              type="text"
              value={preferredLocation}
              onChange={(e) => setPreferredLocation(e.target.value)}
              placeholder="Delhi NCR, Bengaluru, Remote..."
              className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-600"
            />
          </div>
          <p className="text-xs text-slate-500 pt-1">
            You can store up to 5 resume versions ({resumes.length}/5 used). Stored files are encrypted at rest with AES-256.
          </p>
        </div>
      </form>

      {/* Resume Versions & ATS Trend History (FR-2.5, FR-7.4) */}
      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm">
        <h2 className="text-lg font-semibold text-slate-900 mb-4">Your Resume Versions & ATS Score Trend</h2>
        {resumes.length === 0 ? (
          <p className="text-sm text-slate-500">No resumes uploaded yet. Upload your first PDF or DOCX above.</p>
        ) : (
          <div className="divide-y divide-slate-200">
            {resumes.map((r) => (
              <div key={r.resume_id} className="py-3 flex flex-wrap items-center justify-between gap-4">
                <div className="flex items-center gap-3">
                  <FileText className="w-5 h-5 text-blue-700" />
                  <div>
                    <p className="text-sm font-semibold text-slate-900">{r.file_name}</p>
                    <p className="text-xs text-slate-500">
                      {r.target_role || "General"} • {(r.file_size / 1024).toFixed(1)} KB •{" "}
                      {new Date(r.uploaded_at).toLocaleString()}
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-3">
                  <span
                    className={`px-2.5 py-1 rounded-full text-xs font-semibold ${
                      (r.ats_score_display || 0) >= 75
                        ? "bg-emerald-100 text-emerald-800"
                        : (r.ats_score_display || 0) >= 50
                        ? "bg-amber-100 text-amber-800"
                        : "bg-red-100 text-red-800"
                    }`}
                  >
                    ATS: {r.ats_score_display ?? "-"} / 100
                  </span>
                  <button
                    type="button"
                    onClick={() => onSelectResume(r.resume_id)}
                    className="px-3 py-1.5 rounded-lg bg-slate-100 hover:bg-slate-200 text-slate-800 text-xs font-semibold"
                  >
                    View Analysis
                  </button>
                  <button
                    type="button"
                    onClick={() => handleDelete(r.resume_id)}
                    title="Delete resume version"
                    className="p-1.5 rounded-lg text-slate-500 hover:text-red-700 hover:bg-red-50"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
