import { useState } from "react";
import { getStats } from "@/lib/api";
import { getCurrentUser } from "@/lib/auth";
import { useToast } from "@/hooks/use-toast";
import { BrainCircuit, Database, MessageSquare, GitBranch, Activity, Zap, ArrowRight } from "lucide-react";

interface DashboardHomeProps {
  onNavigate: (section: string) => void;
}

const DashboardHome = ({ onNavigate }: DashboardHomeProps) => {
  const user = getCurrentUser();
  const { toast } = useToast();

  const quickActions = [
    {
      icon: GitBranch,
      title: "Ingest a Repository",
      description: "Index a GitHub repo to start querying its codebase with AI.",
      action: () => onNavigate("repositories"),
      cta: "Go to Repositories",
      color: "text-primary",
      bg: "bg-primary/10 border-primary/20",
    },
    {
      icon: MessageSquare,
      title: "Start Chatting",
      description: "Ask questions about your code — get answers with file references.",
      action: () => onNavigate("chat"),
      cta: "Open Chat",
      color: "text-success",
      bg: "bg-success/10 border-success/20",
    },
    {
      icon: Database,
      title: "View Stats",
      description: "Check how many chunks are indexed in your vector collection.",
      action: () => onNavigate("repositories"),
      cta: "View Stats",
      color: "text-warning",
      bg: "bg-warning/10 border-warning/20",
    },
  ];

  const features = [
    { icon: Zap, label: "Semantic search over code" },
    { icon: Activity, label: "File path + line references" },
    { icon: BrainCircuit, label: "AI-powered explanations" },
  ];

  return (
    <div className="space-y-8 animate-fade-in">
      {/* Welcome */}
      <div className="rounded-2xl overflow-hidden relative border border-border shadow-card">
        <div className="absolute inset-0 gradient-primary opacity-10" />
        <div className="absolute top-0 right-0 w-64 h-64 rounded-full bg-primary/5 blur-3xl" />
        <div className="relative px-6 py-8">
          <div className="flex items-center gap-3 mb-4">
            <div className="w-10 h-10 rounded-xl gradient-primary flex items-center justify-center shadow-glow">
              <BrainCircuit className="w-5 h-5 text-primary-foreground" />
            </div>
            <div>
              <p className="text-xs text-muted-foreground font-medium uppercase tracking-wider">Dashboard</p>
              <h2 className="text-lg font-semibold text-foreground">Welcome back, {user?.name} 👋</h2>
            </div>
          </div>
          <p className="text-sm text-muted-foreground max-w-lg">
            Your AI-powered codebase assistant is ready. Ingest repositories and ask natural language questions about any part of your code.
          </p>
          <div className="flex flex-wrap gap-3 mt-5">
            {features.map(({ icon: Icon, label }) => (
              <div key={label} className="flex items-center gap-2 px-3 py-1.5 rounded-full bg-muted border border-border text-xs text-muted-foreground">
                <Icon className="w-3.5 h-3.5 text-primary" />
                {label}
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Quick actions */}
      <div>
        <h3 className="text-sm font-semibold text-foreground mb-3">Quick Actions</h3>
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          {quickActions.map(({ icon: Icon, title, description, action, cta, color, bg }) => (
            <div
              key={title}
              className="rounded-xl border border-border bg-card p-5 shadow-card hover:border-primary/30 transition-all group cursor-pointer"
              onClick={action}
            >
              <div className={`w-9 h-9 rounded-lg border flex items-center justify-center mb-4 ${bg}`}>
                <Icon className={`w-4.5 h-4.5 ${color}`} style={{ width: "1.125rem", height: "1.125rem" }} />
              </div>
              <h4 className="text-sm font-semibold text-foreground mb-1">{title}</h4>
              <p className="text-xs text-muted-foreground leading-relaxed mb-4">{description}</p>
              <button
                onClick={(e) => { e.stopPropagation(); action(); }}
                className="flex items-center gap-1.5 text-xs font-medium text-primary hover:text-primary/80 transition-colors group-hover:gap-2"
              >
                {cta}
                <ArrowRight className="w-3.5 h-3.5 transition-all" />
              </button>
            </div>
          ))}
        </div>
      </div>

      {/* Status */}
      <div className="rounded-xl border border-border bg-card p-5 shadow-card">
        <h3 className="text-sm font-semibold text-foreground mb-4">System Status</h3>
        <div className="space-y-3">
          <div className="flex items-center justify-between py-2 border-b border-border">
            <span className="text-sm text-muted-foreground">Backend API</span>
            <span className="flex items-center gap-1.5 text-xs text-muted-foreground">
              <span className="w-2 h-2 rounded-full bg-warning animate-pulse" />
              http://localhost:8000
            </span>
          </div>
          <div className="flex items-center justify-between py-2 border-b border-border">
            <span className="text-sm text-muted-foreground">Auth</span>
            <span className="flex items-center gap-1.5 text-xs text-success">
              <span className="w-2 h-2 rounded-full bg-success" />
              Mock (local)
            </span>
          </div>
          <div className="flex items-center justify-between py-2">
            <span className="text-sm text-muted-foreground">Vector DB</span>
            <span className="text-xs text-muted-foreground">Connected via /stats</span>
          </div>
        </div>
      </div>
    </div>
  );
};

export default DashboardHome;
