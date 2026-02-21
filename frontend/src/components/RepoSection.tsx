import { useState, useEffect } from "react";
import { listRepos, ingestRepo, deleteRepo, Repo } from "@/lib/api";
import { useToast } from "@/hooks/use-toast";
import { 
  GitBranch, 
  Trash2, 
  RefreshCw, 
  Plus, 
  Loader2, 
  CheckCircle2, 
  AlertCircle,
  Clock,
  FileCode,
  Layers
} from "lucide-react";

const RepoSection = () => {
  const { toast } = useToast();
  const [repos, setRepos] = useState<Repo[]>([]);
  const [loading, setLoading] = useState(true);
  const [newRepoUrl, setNewRepoUrl] = useState("");
  const [ingesting, setIngesting] = useState(false);
  const [progress, setProgress] = useState(0);
  const [currentJob, setCurrentJob] = useState("");

  const fetchRepos = async () => {
    try {
      const data = await listRepos();
      setRepos(data.repos);
    } catch (err: any) {
      toast({
        title: "Failed to load repositories",
        description: err.message,
        variant: "destructive",
      });
    } finally {
      setLoading(false);
    }
  };

  // Poll for progress updates
  useEffect(() => {
    fetchRepos();
    const interval = setInterval(fetchRepos, 3000); // Poll every 3 seconds
    return () => clearInterval(interval);
  }, []);

  // Simulate progress animation while ingesting
  useEffect(() => {
    let interval: NodeJS.Timeout;
    if (ingesting) {
      setProgress(0);
      interval = setInterval(() => {
        setProgress(prev => {
          if (prev >= 90) return prev; // Hold at 90% until complete
          return prev + Math.random() * 15; // Random increment
        });
      }, 1000);
    } else {
      setProgress(100);
    }
    return () => clearInterval(interval);
  }, [ingesting]);

  const handleIngest = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newRepoUrl.trim()) return;

    setIngesting(true);
    setProgress(0);
    setCurrentJob("Initializing...");

    try {
      const result = await ingestRepo(newRepoUrl.trim());
      setCurrentJob(`Ingesting: ${result.repo_name}`);
      toast({
        title: "Ingestion started",
        description: `Job ID: ${result.job_id}`,
      });
      setNewRepoUrl("");
      
      // Poll until complete
      const checkInterval = setInterval(async () => {
        await fetchRepos();
        const repo = repos.find(r => r.name === result.repo_name);
        if (repo?.status === "ready") {
          clearInterval(checkInterval);
          setIngesting(false);
          setProgress(100);
          toast({ title: "Ingestion complete!" });
        } else if (repo?.status === "error") {
          clearInterval(checkInterval);
          setIngesting(false);
          toast({ title: "Ingestion failed", variant: "destructive" });
        }
      }, 2000);

    } catch (err: any) {
      toast({
        title: "Ingestion failed",
        description: err.message,
        variant: "destructive",
      });
      setIngesting(false);
    }
  };

  const handleDelete = async (repoName: string) => {
    if (!confirm(`Delete repository "${repoName}"?`)) return;

    try {
      await deleteRepo(repoName);
      toast({ title: "Repository deleted" });
      await fetchRepos();
    } catch (err: any) {
      toast({
        title: "Delete failed",
        description: err.message,
        variant: "destructive",
      });
    }
  };

  const getStatusIcon = (status: string) => {
    switch (status) {
      case "ready":
        return <CheckCircle2 className="w-4 h-4 text-green-500" />;
      case "processing":
        return <Loader2 className="w-4 h-4 text-blue-500 animate-spin" />;
      case "error":
        return <AlertCircle className="w-4 h-4 text-red-500" />;
      default:
        return <Clock className="w-4 h-4 text-gray-400" />;
    }
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center h-64">
        <Loader2 className="w-8 h-8 animate-spin text-primary" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Add Repo Form */}
      <div className="rounded-xl border border-border bg-card p-6">
        <h2 className="text-lg font-semibold mb-4 flex items-center gap-2">
          <Plus className="w-5 h-5" />
          Add Repository
        </h2>
        <form onSubmit={handleIngest} className="space-y-4">
          <input
            type="url"
            value={newRepoUrl}
            onChange={(e) => setNewRepoUrl(e.target.value)}
            placeholder="https://github.com/username/repo"
            className="w-full px-4 py-3 rounded-xl bg-gray-800 border border-gray-600 text-white placeholder-gray-400 outline-none focus:ring-2 focus:ring-primary"
            disabled={ingesting}
            style={{ color: 'white' }}
          />
          
          {/* Progress Bar */}
          {ingesting && (
            <div className="space-y-2">
              <div className="flex justify-between text-sm text-gray-300">
                <span>{currentJob}</span>
                <span>{Math.round(progress)}%</span>
              </div>
              <div className="h-2 bg-gray-700 rounded-full overflow-hidden">
                <div 
                  className="h-full bg-gradient-to-r from-blue-500 to-purple-500 transition-all duration-500 ease-out"
                  style={{ width: `${Math.min(progress, 100)}%` }}
                />
              </div>
              <p className="text-xs text-gray-400">
                Cloning → Parsing → Chunking → Embedding → Storing
              </p>
            </div>
          )}
          
          <button
            type="submit"
            disabled={ingesting || !newRepoUrl.trim()}
            className="w-full py-3 rounded-xl bg-primary text-white font-medium hover:opacity-90 disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2"
          >
            {ingesting ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                Ingesting... {Math.round(progress)}%
              </>
            ) : (
              <>
                <GitBranch className="w-4 h-4" />
                Ingest Repository
              </>
            )}
          </button>
        </form>
        <p className="text-xs text-gray-400 mt-2">
          Supports public GitHub repositories
        </p>
      </div>

      {/* Repo List */}
      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <h3 className="text-lg font-semibold">Your Repositories ({repos.length})</h3>
          <button
            onClick={fetchRepos}
            className="p-2 hover:bg-gray-800 rounded-lg transition-colors"
          >
            <RefreshCw className="w-4 h-4" />
          </button>
        </div>

        {repos.length === 0 ? (
          <div className="text-center py-12 border border-dashed border-gray-600 rounded-xl">
            <GitBranch className="w-12 h-12 text-gray-500 mx-auto mb-3" />
            <p className="text-gray-400">No repositories yet</p>
          </div>
        ) : (
          <div className="grid gap-3">
            {repos.map((repo) => (
              <div
                key={repo.name}
                className="flex items-center justify-between p-4 rounded-xl border border-gray-700 bg-gray-800/50 hover:border-primary/50 transition-colors"
              >
                <div className="flex-1 min-w-0">
                  <div className="flex items-center gap-2 mb-1">
                    <GitBranch className="w-4 h-4 text-primary" />
                    <span className="font-medium text-white truncate">{repo.name}</span>
                    {getStatusIcon(repo.status)}
                  </div>
                  
                  <div className="flex items-center gap-4 text-xs text-gray-400">
                    <span className="truncate">{repo.url}</span>
                    {repo.files_count !== undefined && (
                      <span className="flex items-center gap-1">
                        <FileCode className="w-3 h-3" />
                        {repo.files_count} files
                      </span>
                    )}
                    {repo.chunks_count !== undefined && (
                      <span className="flex items-center gap-1">
                        <Layers className="w-3 h-3" />
                        {repo.chunks_count} chunks
                      </span>
                    )}
                  </div>

                  {repo.status === "processing" && (
                    <div className="mt-2">
                      <div className="h-1.5 bg-gray-700 rounded-full overflow-hidden">
                        <div 
                          className="h-full bg-blue-500 animate-pulse"
                          style={{ width: `${repo.progress || 50}%` }}
                        />
                      </div>
                      <span className="text-xs text-gray-400">{repo.progress || 0}%</span>
                    </div>
                  )}
                </div>

                <button
                  onClick={() => handleDelete(repo.name)}
                  className="p-2 text-gray-400 hover:text-red-400 hover:bg-red-400/10 rounded-lg transition-colors ml-4"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};

export default RepoSection;