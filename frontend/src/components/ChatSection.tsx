import { useState, useRef, useEffect } from "react";
import { queryRepo, QueryResponse, Source, listRepos } from "@/lib/api";
import { useToast } from "@/hooks/use-toast";
import {
  Send,
  Loader2,
  Bot,
  ChevronDown,
  ChevronUp,
  FileCode,
  Hash,
  Sparkles,
  MessageSquare,
  Code2,
  GitBranch,
  CheckCircle2,
} from "lucide-react";

interface Message {
  id: string;
  role: "user" | "assistant";
  content: string;
  sources?: Source[];
  timestamp: Date;
}

interface Repo {
  name: string;
  url: string;
  status: string;
}

const SourceCard = ({ source }: { source: Source }) => {
  const [expanded, setExpanded] = useState(false);

  return (
    <div className="rounded-lg border border-border bg-card overflow-hidden">
      <button
        onClick={() => setExpanded(!expanded)}
        className="w-full flex items-center gap-3 px-3 py-2.5 hover:bg-muted/30 transition-colors text-left"
      >
        <FileCode className="w-3.5 h-3.5 text-primary flex-shrink-0" />
        <span className="flex-1 text-xs font-mono text-foreground truncate">
          {source.file_path}
        </span>

        {source.line_numbers && (
          <span className="flex items-center gap-1 text-xs text-muted-foreground flex-shrink-0">
            <Hash className="w-3 h-3" />
            {source.line_numbers}
          </span>
        )}

        {source.score !== undefined && (
          <span
            className={`text-xs font-medium px-1.5 py-0.5 rounded ${
              source.score > 85
                ? "text-green-400 bg-green-400/10"
                : source.score > 70
                ? "text-yellow-400 bg-yellow-400/10"
                : "text-gray-400 bg-gray-400/10"
            }`}
          >
            {typeof source.score === 'number' ? source.score.toFixed(0) : source.score}%
          </span>
        )}

        {expanded ? (
          <ChevronUp className="w-3.5 h-3.5 text-muted-foreground" />
        ) : (
          <ChevronDown className="w-3.5 h-3.5 text-muted-foreground" />
        )}
      </button>

      {expanded && source.snippet && (
        <div className="border-t border-border">
          <pre className="p-3 text-xs font-mono text-foreground overflow-x-auto max-h-64 overflow-y-auto bg-muted/30">
            <code>{source.snippet}</code>
          </pre>
        </div>
      )}
    </div>
  );
};

const ChatWelcome = ({ onQuestionClick, repos, selectedRepo, onSelectRepo }: { 
  onQuestionClick: (q: string) => void;
  repos: Repo[];
  selectedRepo: string;
  onSelectRepo: (repo: string) => void;
}) => {
  const suggestions = [
    "What is the main purpose of this repository?",
    "How do I run this project locally?",
    "What are the key technologies used?",
    "Explain the project structure",
    "How does authentication work?",
    "What API endpoints are available?",
  ];

  const readyRepos = repos.filter(r => r.status === "ready");

  return (
    <div className="flex flex-col items-center justify-center h-full text-center px-4 py-12">
      <div className="w-16 h-16 rounded-2xl bg-primary/10 flex items-center justify-center mb-6">
        <Bot className="w-8 h-8 text-primary" />
      </div>
      
      <h2 className="text-2xl font-bold mb-2">Codebase Assistant</h2>
      <p className="text-muted-foreground mb-6 max-w-md">
        Ask questions about your ingested repositories. Get instant answers with code references.
      </p>

      {/* Repo Selector */}
      <div className="w-full max-w-md mb-8">
        <label className="text-sm text-muted-foreground mb-2 block text-left">
          Select Repository to Query
        </label>
        <select
          value={selectedRepo}
          onChange={(e) => onSelectRepo(e.target.value)}
          className="w-full px-4 py-3 rounded-xl bg-gray-800 border border-gray-600 text-white outline-none focus:ring-2 focus:ring-primary"
          style={{ color: 'white', backgroundColor: '#1f2937' }}
        >
          <option value="">All Repositories</option>
          {readyRepos.map((repo) => (
            <option key={repo.name} value={repo.name}>
              {repo.name} {repo.status === "ready" ? "✓" : ""}
            </option>
          ))}
        </select>
        {selectedRepo && (
          <p className="text-xs text-green-400 mt-2 text-left flex items-center gap-1">
            <CheckCircle2 className="w-3 h-3" />
            Querying: <strong>{selectedRepo}</strong>
          </p>
        )}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3 w-full max-w-2xl">
        {suggestions.map((question, i) => (
          <button
            key={i}
            onClick={() => onQuestionClick(question)}
            className="p-4 text-left rounded-xl border border-border bg-card hover:bg-accent hover:border-primary/50 transition-all group"
          >
            <MessageSquare className="w-4 h-4 text-muted-foreground mb-2 group-hover:text-primary" />
            <span className="text-sm text-foreground">{question}</span>
          </button>
        ))}
      </div>

      <div className="flex items-center gap-6 mt-12 text-muted-foreground">
        <div className="flex items-center gap-2">
          <Code2 className="w-4 h-4" />
          <span className="text-xs">Code Analysis</span>
        </div>
        <div className="flex items-center gap-2">
          <GitBranch className="w-4 h-4" />
          <span className="text-xs">Multi-repo Support</span>
        </div>
        <div className="flex items-center gap-2">
          <Sparkles className="w-4 h-4" />
          <span className="text-xs">AI-Powered</span>
        </div>
      </div>
    </div>
  );
};

const ChatSection = () => {
  const { toast } = useToast();
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [repos, setRepos] = useState<Repo[]>([]);
  const [selectedRepo, setSelectedRepo] = useState("");
  const bottomRef = useRef<HTMLDivElement>(null);

  // Load repos on mount
  useEffect(() => {
    loadRepos();
  }, []);

  const loadRepos = async () => {
    try {
      const data = await listRepos();
      setRepos(data.repos || []);
      // Auto-select first ready repo if none selected
      const readyRepos = data.repos?.filter((r: Repo) => r.status === "ready") || [];
      if (readyRepos.length > 0 && !selectedRepo) {
        setSelectedRepo(readyRepos[0].name);
      }
    } catch (err) {
      console.error("Failed to load repos:", err);
    }
  };

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleSend = async (question: string = input) => {
    const trimmedQuestion = question.trim();
    if (!trimmedQuestion || loading) return;

    const userMsg: Message = {
      id: Date.now().toString(),
      role: "user",
      content: trimmedQuestion,
      timestamp: new Date(),
    };

    setMessages((prev) => [...prev, userMsg]);
    setInput("");
    setLoading(true);

    try {
      // Pass selected repo as filter
      const response: QueryResponse = await queryRepo(
        trimmedQuestion, 
        selectedRepo || undefined
      );

      const assistantMsg: Message = {
        id: (Date.now() + 1).toString(),
        role: "assistant",
        content: response.answer,
        sources: response.sources,
        timestamp: new Date(),
      };

      setMessages((prev) => [...prev, assistantMsg]);
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Query failed";

      toast({
        title: "Query failed",
        description: msg,
        variant: "destructive",
      });
    } finally {
      setLoading(false);
    }
  };

  // Show welcome screen if no messages
  if (messages.length === 0) {
    return (
      <div className="flex flex-col h-full">
        <ChatWelcome 
          onQuestionClick={handleSend} 
          repos={repos}
          selectedRepo={selectedRepo}
          onSelectRepo={setSelectedRepo}
        />
        
        {/* Input at bottom */}
        <div className="border-t border-border p-4 bg-background">
          <div className="flex gap-2 max-w-3xl mx-auto">
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && handleSend()}
              placeholder={selectedRepo ? `Ask about ${selectedRepo}...` : "Ask about your codebase..."}
              className="flex-1 px-4 py-3 rounded-xl bg-gray-800 border border-gray-600 text-white placeholder-gray-400 outline-none focus:ring-2 focus:ring-primary"
              style={{ color: 'white', backgroundColor: '#1f2937' }}
            />
            <button
              onClick={() => handleSend()}
              disabled={loading || !input.trim()}
              className="px-4 py-3 bg-primary text-primary-foreground rounded-xl hover:opacity-90 disabled:opacity-50 transition-opacity"
            >
              {loading ? (
                <Loader2 className="w-5 h-5 animate-spin" />
              ) : (
                <Send className="w-5 h-5" />
              )}
            </button>
          </div>
        </div>
      </div>
    );
  }

  // Regular chat view with messages
  return (
    <div className="flex flex-col h-full">
      {/* Repo selector bar */}
      <div className="border-b border-border p-3 bg-background flex items-center justify-between">
        <div className="flex items-center gap-2">
          <GitBranch className="w-4 h-4 text-primary" />
          <select
            value={selectedRepo}
            onChange={(e) => setSelectedRepo(e.target.value)}
            className="bg-transparent text-sm text-foreground outline-none cursor-pointer"
            style={{ color: 'white' }}
          >
            <option value="">All Repositories</option>
            {repos.filter(r => r.status === "ready").map((repo) => (
              <option key={repo.name} value={repo.name}>
                {repo.name}
              </option>
            ))}
          </select>
        </div>
        <button
          onClick={() => setMessages([])}
          className="text-xs text-muted-foreground hover:text-foreground"
        >
          New Chat
        </button>
      </div>

      {/* Messages */}
      <div className="flex-1 overflow-y-auto space-y-6 p-4">
        {messages.map((msg) =>
          msg.role === "user" ? (
            <div key={msg.id} className="flex justify-end">
              <div className="bg-primary text-primary-foreground px-4 py-3 rounded-2xl rounded-tr-sm max-w-[80%]">
                <p className="text-sm">{msg.content}</p>
              </div>
            </div>
          ) : (
            <div key={msg.id} className="space-y-3">
              <div className="bg-card border border-border rounded-2xl rounded-tl-sm p-4 max-w-[90%]">
                <div className="prose prose-invert max-w-none">
                  <div 
                    className="whitespace-pre-wrap text-sm leading-relaxed text-gray-100"
                    dangerouslySetInnerHTML={{ 
                      __html: msg.content
                        .replace(/\*\*(.*?)\*\*/g, '<strong class="text-primary">$1</strong>')
                        .replace(/### (.*)/g, '<h3 class="text-lg font-semibold mt-4 mb-2">$1</h3>')
                        .replace(/## (.*)/g, '<h2 class="text-xl font-bold mt-4 mb-2">$1</h2>')
                    }}
                  />
                </div>
              </div>
              
              {msg.sources && msg.sources.length > 0 && (
                <div className="pl-4 space-y-2">
                  <p className="text-xs text-muted-foreground font-medium">
                    Sources ({msg.sources.length}) {selectedRepo && `- from ${selectedRepo}`}
                  </p>
                  {msg.sources.map((s, i) => (
                    <SourceCard key={i} source={s} />
                  ))}
                </div>
              )}
            </div>
          )
        )}
        <div ref={bottomRef} />
      </div>

      {/* Input */}
      <div className="border-t border-border p-4 bg-background">
        <div className="flex gap-2 max-w-3xl mx-auto">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && handleSend()}
            placeholder={selectedRepo ? `Ask about ${selectedRepo}...` : "Ask a follow-up question..."}
            className="flex-1 px-4 py-3 rounded-xl bg-gray-800 border border-gray-600 text-white placeholder-gray-400 outline-none focus:ring-2 focus:ring-primary"
            style={{ color: 'white', backgroundColor: '#1f2937' }}
          />
          <button
            onClick={() => handleSend()}
            disabled={loading || !input.trim()}
            className="px-4 py-3 bg-primary text-primary-foreground rounded-xl hover:opacity-90 disabled:opacity-50 transition-opacity"
          >
            {loading ? (
              <Loader2 className="w-5 h-5 animate-spin" />
            ) : (
              <Send className="w-5 h-5" />
            )}
          </button>
        </div>
      </div>
    </div>
  );
};

export default ChatSection;