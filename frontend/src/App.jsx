import React, { useEffect, useState } from "react";
import { api, clearAuthSession, getStoredUser, getToken, setAuthSession } from "./api";
import Navbar from "./components/Navbar";
import AuthPage from "./components/AuthPage";
import UploadPage from "./components/UploadPage";
import AnalysisDashboard from "./components/AnalysisDashboard";
import JobMatchesPage from "./components/JobMatchesPage";
import RecruiterPage from "./components/RecruiterPage";
import AdminPage from "./components/AdminPage";
import ProfilePage from "./components/ProfilePage";

export default function App() {
  const [user, setUser] = useState(() => (getToken() ? getStoredUser() : null));
  const [activeTab, setActiveTab] = useState(() => {
    const u = getStoredUser();
    if (!u) return "login";
    if (u.role === "ADMIN") return "admin";
    if (u.role === "RECRUITER") return "recruiter";
    return "dashboard";
  });

  const [resumes, setResumes] = useState([]);
  const [selectedResumeId, setSelectedResumeId] = useState(null);
  const [analysis, setAnalysis] = useState(null);

  const loadSeekerData = async (targetResumeId = null) => {
    try {
      const list = await api.listResumes();
      setResumes(list);
      const completed = list.filter((r) => r.status === "completed");
      const pickId = targetResumeId || completed[0]?.resume_id || null;
      setSelectedResumeId(pickId);
      if (pickId) {
        const res = await api.getAnalysis(pickId);
        setAnalysis(res);
      } else {
        setAnalysis(null);
      }
    } catch {
      // ignore if session expired
    }
  };

  useEffect(() => {
    if (user && user.role === "JOB_SEEKER") {
      loadSeekerData();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user?.user_id]);

  const handleAuthenticated = (loggedInUser) => {
    setUser(loggedInUser);
    if (loggedInUser.role === "ADMIN") setActiveTab("admin");
    else if (loggedInUser.role === "RECRUITER") setActiveTab("recruiter");
    else setActiveTab("upload");
  };

  const handleLogout = () => {
    clearAuthSession();
    setUser(null);
    setResumes([]);
    setSelectedResumeId(null);
    setAnalysis(null);
    setActiveTab("login");
  };

  const handleSelectResume = async (resumeId) => {
    setSelectedResumeId(resumeId);
    try {
      const res = await api.getAnalysis(resumeId);
      setAnalysis(res);
      setActiveTab("dashboard");
    } catch {
      // ignore
    }
  };

  const handleUploaded = async (newResumeId) => {
    await loadSeekerData(newResumeId);
    setActiveTab("dashboard");
  };

  const handleDeletedResume = async (deletedId) => {
    const nextId = selectedResumeId === deletedId ? null : selectedResumeId;
    await loadSeekerData(nextId);
  };

  const handleUserUpdated = (updatedUser) => {
    const token = getToken();
    if (token) setAuthSession(token, updatedUser);
    setUser(updatedUser);
  };

  return (
    <div className="min-h-screen flex flex-col bg-slate-50">
      <Navbar user={user} activeTab={activeTab} setActiveTab={setActiveTab} onLogout={handleLogout} />

      <main className="flex-1">
        {!user && <AuthPage onAuthenticated={handleAuthenticated} />}

        {user && user.role === "JOB_SEEKER" && activeTab === "dashboard" && (
          <AnalysisDashboard
            analysis={analysis}
            resumes={resumes}
            selectedResumeId={selectedResumeId}
            onSelectResume={handleSelectResume}
            onAnalysisUpdated={(updated) => setAnalysis(updated)}
            onGoUpload={() => setActiveTab("upload")}
            onGoMatches={() => setActiveTab("matches")}
          />
        )}

        {user && user.role === "JOB_SEEKER" && activeTab === "upload" && (
          <UploadPage
            resumes={resumes}
            onUploaded={handleUploaded}
            onSelectResume={handleSelectResume}
            onDeleted={handleDeletedResume}
          />
        )}

        {user && user.role === "JOB_SEEKER" && activeTab === "matches" && (
          <JobMatchesPage
            selectedResumeId={selectedResumeId}
            onGoUpload={() => setActiveTab("upload")}
          />
        )}

        {user && user.role === "RECRUITER" && activeTab === "recruiter" && (
          <RecruiterPage user={user} />
        )}

        {user && user.role === "ADMIN" && activeTab === "admin" && <AdminPage />}

        {user && activeTab === "profile" && (
          <ProfilePage user={user} onUserUpdated={handleUserUpdated} onDeleted={handleLogout} />
        )}
      </main>
    </div>
  );
}
