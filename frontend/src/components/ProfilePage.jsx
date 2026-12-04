import React, { useState } from "react";
import { Download, ShieldCheck, Trash2 } from "lucide-react";
import { api } from "../api";

export default function ProfilePage({ user, onUserUpdated, onDeleted }) {
  const [fullName, setFullName] = useState(user.full_name || "");
  const [company, setCompany] = useState(user.company || "");
  const [optInRecruiter, setOptInRecruiter] = useState(Boolean(user.opt_in_recruiter));
  const [consentContact, setConsentContact] = useState(Boolean(user.consent_contact_sharing));
  const [saving, setSaving] = useState(false);
  const [msg, setMsg] = useState("");
  const [error, setError] = useState("");

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    setMsg("");
    setError("");
    try {
      const updated = await api.updateMe({
        full_name: fullName,
        company: user.role === "RECRUITER" ? company : undefined,
        opt_in_recruiter: user.role === "JOB_SEEKER" ? optInRecruiter : undefined,
        consent_contact_sharing: user.role === "JOB_SEEKER" ? consentContact : undefined,
      });
      onUserUpdated(updated);
      setMsg("Profile & privacy preferences saved.");
    } catch (err) {
      setError(err.message);
    } finally {
      setSaving(false);
    }
  };

  const handleExport = async () => {
    try {
      const payload = await api.exportMe();
      const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "resumeiq_my_data.json";
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err.message);
    }
  };

  const handleDeleteAccount = async () => {
    if (!window.confirm("Permanently delete your account and all uploaded resumes?")) return;
    try {
      await api.deleteMe();
      onDeleted();
    } catch (err) {
      setError(err.message);
    }
  };

  return (
    <div className="max-w-3xl mx-auto px-4 sm:px-6 py-8 space-y-6">
      <h1 className="text-2xl font-bold text-slate-900">Profile & Privacy Settings</h1>

      {error && <div className="p-3 rounded-lg bg-red-50 border border-red-200 text-red-800 text-sm">{error}</div>}
      {msg && <div className="p-3 rounded-lg bg-teal-50 border border-teal-200 text-teal-800 text-sm">{msg}</div>}

      <form onSubmit={handleSave} className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-4">
        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">Full Name</label>
          <input
            required
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
            className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
          />
        </div>
        <div>
          <label className="block text-xs font-semibold text-slate-700 mb-1">Email (Login Identifier)</label>
          <input
            disabled
            value={user.email}
            className="w-full px-3 py-2 border border-slate-200 rounded-lg text-sm bg-slate-50 text-slate-500"
          />
        </div>
        {user.role === "RECRUITER" && (
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">Company</label>
            <input
              value={company}
              onChange={(e) => setCompany(e.target.value)}
              className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
            />
          </div>
        )}

        {user.role === "JOB_SEEKER" && (
          <div className="pt-3 border-t border-slate-200 space-y-3">
            <h2 className="text-sm font-bold text-slate-900 flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-teal-600" />
              Recruiter Visibility & Consent (DPDP / GDPR)
            </h2>
            <label className="flex items-start gap-2.5 text-sm text-slate-700 cursor-pointer">
              <input
                type="checkbox"
                checked={optInRecruiter}
                onChange={(e) => {
                  setOptInRecruiter(e.target.checked);
                  if (!e.target.checked) setConsentContact(false);
                }}
                className="mt-1"
              />
              <span>
                Opt in to appear in Recruiters' ranked candidate lists for matching jobs (BR-5)
              </span>
            </label>
            <label className="flex items-start gap-2.5 text-sm text-slate-700 cursor-pointer">
              <input
                type="checkbox"
                checked={consentContact}
                onChange={(e) => {
                  setConsentContact(e.target.checked);
                  if (e.target.checked) setOptInRecruiter(true);
                }}
                className="mt-1"
              />
              <span>
                Consent to share my name, email, phone, and links with Recruiters (FR-8.4)
              </span>
            </label>
          </div>
        )}

        <button
          type="submit"
          disabled={saving}
          className="px-5 py-2.5 rounded-lg bg-blue-700 hover:bg-blue-800 text-white text-sm font-semibold"
        >
          {saving ? "Saving..." : "Save Changes"}
        </button>
      </form>

      {/* Data Portability & Account Deletion (Section 8.2, FR-1.6) */}
      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-sm font-bold text-slate-900">Your Personal Data Rights</h2>
          <p className="text-xs text-slate-500 mt-0.5">
            Download a machine-readable JSON export of your profile and parsed resumes, or delete your account.
          </p>
        </div>
        <div className="flex gap-3">
          <button
            type="button"
            onClick={handleExport}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg border border-slate-300 bg-white hover:bg-slate-50 text-xs font-semibold text-slate-800"
          >
            <Download className="w-3.5 h-3.5" />
            Export My Data (JSON)
          </button>
          <button
            type="button"
            onClick={handleDeleteAccount}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-red-600 hover:bg-red-700 text-xs font-semibold text-white"
          >
            <Trash2 className="w-3.5 h-3.5" />
            Delete Account
          </button>
        </div>
      </div>
    </div>
  );
}
