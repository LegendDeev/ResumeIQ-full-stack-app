import React from "react";
import { LogOut, UserCircle2, Shield, Briefcase, FileText, Upload } from "lucide-react";

export default function Navbar({ user, activeTab, setActiveTab, onLogout }) {
  const seekerTabs = [
    { id: "dashboard", label: "Dashboard", icon: FileText },
    { id: "upload", label: "Upload", icon: Upload },
    { id: "matches", label: "Job Matches", icon: Briefcase },
    { id: "profile", label: "Profile", icon: UserCircle2 },
  ];

  const recruiterTabs = [
    { id: "recruiter", label: "Recruiter Hub", icon: Briefcase },
    { id: "profile", label: "Profile", icon: UserCircle2 },
  ];

  const adminTabs = [
    { id: "admin", label: "Admin Panel", icon: Shield },
    { id: "profile", label: "Profile", icon: UserCircle2 },
  ];

  const tabs =
    user?.role === "ADMIN"
      ? adminTabs
      : user?.role === "RECRUITER"
      ? recruiterTabs
      : seekerTabs;

  return (
    <header className="navy-header text-white shadow-sm sticky top-0 z-30">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
        <button
          type="button"
          onClick={() => setActiveTab(tabs[0].id)}
          className="flex items-center gap-2.5 text-left focus:outline-none focus:ring-2 focus:ring-teal-400 rounded px-1"
        >
          <span className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-teal-600 font-bold text-white">
            R
          </span>
          <span className="text-lg font-bold tracking-tight">ResumeIQ</span>
        </button>

        {user && (
          <nav aria-label="Primary Navigation" className="flex items-center gap-1 sm:gap-2 overflow-x-auto">
            {tabs.map((tab) => {
              const Icon = tab.icon;
              const active = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  onClick={() => setActiveTab(tab.id)}
                  className={`flex items-center gap-1.5 px-3 py-2 rounded-md text-sm font-medium transition-colors whitespace-nowrap focus:outline-none focus:ring-2 focus:ring-teal-400 ${
                    active
                      ? "bg-blue-600 text-white"
                      : "text-slate-200 hover:bg-slate-800 hover:text-white"
                  }`}
                >
                  <Icon className="w-4 h-4" />
                  <span>{tab.label}</span>
                </button>
              );
            })}
          </nav>
        )}

        {user && (
          <div className="flex items-center gap-3">
            <div className="hidden md:flex flex-col items-end text-xs">
              <span className="font-semibold text-white">{user.full_name}</span>
              <span className="text-teal-300">{user.role.replace("_", " ")}</span>
            </div>
            <button
              type="button"
              onClick={onLogout}
              title="Sign out"
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-md bg-slate-800 hover:bg-slate-700 text-xs font-medium text-slate-100 focus:outline-none focus:ring-2 focus:ring-teal-400"
            >
              <LogOut className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">Logout</span>
            </button>
          </div>
        )}
      </div>
    </header>
  );
}
