import { useState } from "react";
import { Navigate } from "react-router-dom";
import { isAuthenticated } from "@/lib/auth";
import Sidebar from "@/components/Sidebar";
import DashboardHome from "@/components/DashboardHome";
import RepoSection from "@/components/RepoSection";
import ChatSection from "@/components/ChatSection";

const Dashboard = () => {
  const [activeSection, setActiveSection] = useState("dashboard");

  if (!isAuthenticated()) {
    return <Navigate to="/login" replace />;
  }

  const renderSection = () => {
    switch (activeSection) {
      case "dashboard":
        return <DashboardHome onNavigate={setActiveSection} />;
      case "repositories":
        return <RepoSection />;
      case "chat":
        return <ChatSection />;
      default:
        return <DashboardHome onNavigate={setActiveSection} />;
    }
  };

  return (
    <div className="flex h-screen bg-background overflow-hidden">
      <Sidebar activeSection={activeSection} onSectionChange={setActiveSection} />
      <main className="flex-1 overflow-hidden flex flex-col">
        {/* Top bar */}
        <div className="flex-shrink-0 h-14 border-b border-border flex items-center px-6 md:px-8 gap-4">
          <div className="flex-1 min-w-0">
            <h1 className="text-sm font-semibold text-foreground capitalize md:ml-0 ml-10">
              {activeSection}
            </h1>
          </div>
          <div className="flex items-center gap-2 text-xs text-muted-foreground">
            <span className="w-2 h-2 rounded-full bg-success" />
            Connected
          </div>
        </div>

        {/* Content */}
        <div className={`flex-1 overflow-hidden px-6 md:px-8 py-6 ${activeSection === "chat" ? "flex flex-col" : "overflow-y-auto"}`}>
          {activeSection === "chat" ? (
            <div className="flex flex-col h-full max-w-3xl mx-auto w-full">
              {renderSection()}
            </div>
          ) : (
            <div className="max-w-3xl mx-auto w-full">
              {renderSection()}
            </div>
          )}
        </div>
      </main>
    </div>
  );
};

export default Dashboard;
