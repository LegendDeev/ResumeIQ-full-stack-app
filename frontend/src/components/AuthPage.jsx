import React, { useState } from "react";
import { CheckCircle2, Lock, Mail, User, Building2 } from "lucide-react";
import { api, setAuthSession } from "../api";

export default function AuthPage({ onAuthenticated }) {
  const [mode, setMode] = useState("login"); // login | register | reset
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState("JOB_SEEKER");
  const [company, setCompany] = useState("");
  const [consent, setConsent] = useState(true);
  const [resetToken, setResetToken] = useState("");
  const [resetNewPassword, setResetNewPassword] = useState("");
  const [resetRequested, setResetRequested] = useState(false);

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [info, setInfo] = useState("");

  const handleLogin = async (e) => {
    e.preventDefault();
    setError("");
    setInfo("");
    setLoading(true);
    try {
      const data = await api.login({ email, password });
      setAuthSession(data.access_token, data.user);
      onAuthenticated(data.user);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleRegister = async (e) => {
    e.preventDefault();
    setError("");
    setInfo("");
    setLoading(true);
    try {
      const data = await api.register({
        full_name: fullName,
        email,
        password,
        role,
        company: role === "RECRUITER" ? company : undefined,
        consent_storage: consent,
      });
      setAuthSession(data.access_token, data.user);
      onAuthenticated(data.user);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleResetRequest = async (e) => {
    e.preventDefault();
    setError("");
    setInfo("");
    setLoading(true);
    try {
      const res = await api.requestReset(email);
      setResetRequested(true);
      if (res.reset_token) {
        setResetToken(res.reset_token);
      }
      setInfo(res.message);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleResetConfirm = async (e) => {
    e.preventDefault();
    setError("");
    setInfo("");
    setLoading(true);
    try {
      const res = await api.confirmReset(resetToken, resetNewPassword);
      setInfo(res.message);
      setMode("login");
      setResetRequested(false);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const quickFillDemo = async (demoEmail, demoPass) => {
    setError("");
    setLoading(true);
    try {
      const data = await api.login({ email: demoEmail, password: demoPass });
      setAuthSession(data.access_token, data.user);
      onAuthenticated(data.user);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-[calc(100vh-4rem)] flex items-center justify-center px-4 py-10">
      <div className="max-w-5xl w-full bg-white rounded-2xl shadow-lg border border-slate-200 overflow-hidden grid grid-cols-1 md:grid-cols-2">
        {/* Left Hero Panel matching Figure 3 */}
        <div className="bg-slate-50 p-8 sm:p-10 flex flex-col justify-between border-b md:border-b-0 md:border-r border-slate-200">
          <div>
            <span className="inline-block px-3 py-1 rounded-full bg-teal-100 text-teal-800 text-xs font-semibold mb-4">
              AI-Based Resume Analyzer & Job Matcher
            </span>
            <h1 className="text-3xl font-bold text-slate-900 leading-tight mb-6">
              Land your next role with AI-powered insights
            </h1>
            <ul className="space-y-4 text-slate-700 text-sm sm:text-base">
              <li className="flex items-center gap-3">
                <CheckCircle2 className="w-5 h-5 text-teal-600 shrink-0" />
                <span>Instant ATS score for your resume</span>
              </li>
              <li className="flex items-center gap-3">
                <CheckCircle2 className="w-5 h-5 text-teal-600 shrink-0" />
                <span>Smart job matches ranked by fit</span>
              </li>
              <li className="flex items-center gap-3">
                <CheckCircle2 className="w-5 h-5 text-teal-600 shrink-0" />
                <span>Personalized skill-gap report & PDF export</span>
              </li>
            </ul>
          </div>

          <div className="mt-8 pt-6 border-t border-slate-200">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2.5">
              Quick Demo Access
            </p>
            <div className="flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => quickFillDemo("anika@resumeiq.com", "Seeker@1234")}
                className="px-3 py-1.5 text-xs font-medium rounded-lg bg-blue-50 text-blue-800 hover:bg-blue-100 border border-blue-200"
              >
                Job Seeker Demo
              </button>
              <button
                type="button"
                onClick={() => quickFillDemo("recruiter@resumeiq.com", "Recruiter@1234")}
                className="px-3 py-1.5 text-xs font-medium rounded-lg bg-teal-50 text-teal-800 hover:bg-teal-100 border border-teal-200"
              >
                Recruiter Demo
              </button>
              <button
                type="button"
                onClick={() => quickFillDemo("admin@resumeiq.com", "Admin@1234")}
                className="px-3 py-1.5 text-xs font-medium rounded-lg bg-slate-200 text-slate-800 hover:bg-slate-300"
              >
                Admin Demo
              </button>
            </div>
          </div>
        </div>

        {/* Right Form Panel */}
        <div className="p-8 sm:p-10">
          <div className="flex gap-4 border-b border-slate-200 mb-6">
            <button
              type="button"
              onClick={() => { setMode("login"); setError(""); setInfo(""); }}
              className={`pb-2.5 text-sm font-semibold border-b-2 transition-colors ${
                mode === "login"
                  ? "border-blue-600 text-blue-700"
                  : "border-transparent text-slate-500 hover:text-slate-800"
              }`}
            >
              Sign in
            </button>
            <button
              type="button"
              onClick={() => { setMode("register"); setError(""); setInfo(""); }}
              className={`pb-2.5 text-sm font-semibold border-b-2 transition-colors ${
                mode === "register"
                  ? "border-blue-600 text-blue-700"
                  : "border-transparent text-slate-500 hover:text-slate-800"
              }`}
            >
              Create account
            </button>
            <button
              type="button"
              onClick={() => { setMode("reset"); setError(""); setInfo(""); }}
              className={`pb-2.5 text-sm font-semibold border-b-2 transition-colors ${
                mode === "reset"
                  ? "border-blue-600 text-blue-700"
                  : "border-transparent text-slate-500 hover:text-slate-800"
              }`}
            >
              Reset password
            </button>
          </div>

          {error && (
            <div role="alert" className="mb-4 p-3 rounded-lg bg-red-50 border border-red-200 text-red-800 text-sm">
              {error}
            </div>
          )}
          {info && (
            <div className="mb-4 p-3 rounded-lg bg-teal-50 border border-teal-200 text-teal-800 text-sm">
              {info}
            </div>
          )}

          {mode === "login" && (
            <form onSubmit={handleLogin} className="space-y-4">
              <div>
                <label htmlFor="login-email" className="block text-sm font-medium text-slate-700 mb-1">
                  Email
                </label>
                <div className="relative">
                  <Mail className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
                  <input
                    id="login-email"
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="you@example.com"
                    className="w-full pl-9 pr-3 py-2 border border-slate-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-600"
                  />
                </div>
              </div>
              <div>
                <label htmlFor="login-password" className="block text-sm font-medium text-slate-700 mb-1">
                  Password
                </label>
                <div className="relative">
                  <Lock className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
                  <input
                    id="login-password"
                    type="password"
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="••••••••"
                    className="w-full pl-9 pr-3 py-2 border border-slate-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-600"
                  />
                </div>
              </div>
              <button
                type="submit"
                disabled={loading}
                className="w-full py-2.5 rounded-lg bg-blue-700 hover:bg-blue-800 text-white font-semibold text-sm transition disabled:opacity-60"
              >
                {loading ? "Signing in..." : "Login"}
              </button>
            </form>
          )}

          {mode === "register" && (
            <form onSubmit={handleRegister} className="space-y-4">
              <div>
                <label htmlFor="reg-name" className="block text-sm font-medium text-slate-700 mb-1">
                  Full Name
                </label>
                <div className="relative">
                  <User className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
                  <input
                    id="reg-name"
                    type="text"
                    required
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Anika Sharma"
                    className="w-full pl-9 pr-3 py-2 border border-slate-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-600"
                  />
                </div>
              </div>
              <div>
                <label htmlFor="reg-email" className="block text-sm font-medium text-slate-700 mb-1">
                  Email
                </label>
                <input
                  id="reg-email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@example.com"
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-600"
                />
              </div>
              <div>
                <label htmlFor="reg-password" className="block text-sm font-medium text-slate-700 mb-1">
                  Password (8–64 chars, upper, lower, digit)
                </label>
                <input
                  id="reg-password"
                  type="password"
                  required
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Secure#2026"
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-600"
                />
              </div>
              <div>
                <span className="block text-sm font-medium text-slate-700 mb-1.5">I am a:</span>
                <div className="flex gap-4">
                  <label className="flex items-center gap-2 text-sm text-slate-700 cursor-pointer">
                    <input
                      type="radio"
                      name="role"
                      value="JOB_SEEKER"
                      checked={role === "JOB_SEEKER"}
                      onChange={() => setRole("JOB_SEEKER")}
                    />
                    Job Seeker
                  </label>
                  <label className="flex items-center gap-2 text-sm text-slate-700 cursor-pointer">
                    <input
                      type="radio"
                      name="role"
                      value="RECRUITER"
                      checked={role === "RECRUITER"}
                      onChange={() => setRole("RECRUITER")}
                    />
                    Recruiter
                  </label>
                </div>
              </div>
              {role === "RECRUITER" && (
                <div>
                  <label htmlFor="reg-company" className="block text-sm font-medium text-slate-700 mb-1">
                    Company Name
                  </label>
                  <div className="relative">
                    <Building2 className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
                    <input
                      id="reg-company"
                      type="text"
                      required
                      value={company}
                      onChange={(e) => setCompany(e.target.value)}
                      placeholder="InsightLabs"
                      className="w-full pl-9 pr-3 py-2 border border-slate-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-600"
                    />
                  </div>
                </div>
              )}
              <label className="flex items-start gap-2 text-xs text-slate-600 cursor-pointer">
                <input
                  type="checkbox"
                  checked={consent}
                  onChange={(e) => setConsent(e.target.checked)}
                  className="mt-0.5"
                />
                <span>
                  I consent to ResumeIQ storing and analyzing my profile/resume data in accordance with DPDP Act 2023 & GDPR.
                </span>
              </label>
              <button
                type="submit"
                disabled={loading}
                className="w-full py-2.5 rounded-lg bg-blue-700 hover:bg-blue-800 text-white font-semibold text-sm transition disabled:opacity-60"
              >
                {loading ? "Creating account..." : "Create Account"}
              </button>
            </form>
          )}

          {mode === "reset" && !resetRequested && (
            <form onSubmit={handleResetRequest} className="space-y-4">
              <p className="text-sm text-slate-600">
                Enter your registered email to receive a 15-minute password reset token.
              </p>
              <div>
                <label htmlFor="reset-email" className="block text-sm font-medium text-slate-700 mb-1">
                  Email
                </label>
                <input
                  id="reset-email"
                  type="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-blue-600"
                />
              </div>
              <button
                type="submit"
                disabled={loading}
                className="w-full py-2.5 rounded-lg bg-blue-700 hover:bg-blue-800 text-white font-semibold text-sm"
              >
                Send Reset Link
              </button>
            </form>
          )}

          {mode === "reset" && resetRequested && (
            <form onSubmit={handleResetConfirm} className="space-y-4">
              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1">Reset Token</label>
                <input
                  type="text"
                  required
                  value={resetToken}
                  onChange={(e) => setResetToken(e.target.value)}
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-slate-700 mb-1">New Password</label>
                <input
                  type="password"
                  required
                  value={resetNewPassword}
                  onChange={(e) => setResetNewPassword(e.target.value)}
                  placeholder="NewPass#2026"
                  className="w-full px-3 py-2 border border-slate-300 rounded-lg text-sm"
                />
              </div>
              <button
                type="submit"
                disabled={loading}
                className="w-full py-2.5 rounded-lg bg-blue-700 hover:bg-blue-800 text-white font-semibold text-sm"
              >
                Confirm New Password
              </button>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
