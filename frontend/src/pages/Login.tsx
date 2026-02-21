import { useState, useEffect, useRef } from "react";
import { useNavigate, Link } from "react-router-dom";
import { login, verifyOTP, googleLogin } from "@/lib/auth";
import { useToast } from "@/hooks/use-toast";
import { BrainCircuit, Eye, EyeOff, Loader2 } from "lucide-react";

// Google types
declare global {
  interface Window {
    google?: {
      accounts: {
        id: {
          initialize: (config: any) => void;
          renderButton: (element: HTMLElement | null, options: any) => void;
        };
      };
    };
  }
}

const Login = () => {
  const navigate = useNavigate();
  const { toast } = useToast();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [showOtpInput, setShowOtpInput] = useState(false);
  const [otpCode, setOtpCode] = useState("");
  const googleButtonRef = useRef<HTMLDivElement>(null);

  // Initialize Google Sign-In
  useEffect(() => {
    const loadGoogleScript = () => {
      // Skip if already loaded
      if (document.getElementById("google-script")) {
        initializeGoogle();
        return;
      }

      const script = document.createElement("script");
      script.id = "google-script";
      script.src = "https://accounts.google.com/gsi/client";
      script.async = true;
      script.defer = true;
      script.onload = initializeGoogle;
      document.body.appendChild(script);
    };

    const initializeGoogle = () => {
      const clientId = import.meta.env.VITE_GOOGLE_CLIENT_ID;
      
      if (!clientId) {
        console.error("VITE_GOOGLE_CLIENT_ID not set");
        return;
      }

      if (window.google) {
        window.google.accounts.id.initialize({
          client_id: clientId,
          callback: handleGoogleCallback,
          auto_select: false,
          cancel_on_tap_outside: true,
        });

        if (googleButtonRef.current) {
          window.google.accounts.id.renderButton(googleButtonRef.current, {
            theme: "outline",
            size: "large",
            width: "100%",
            text: "continue_with",
            logo_alignment: "left",
          });
        }
      }
    };

    // Small delay to ensure DOM is ready
    const timer = setTimeout(loadGoogleScript, 100);
    return () => clearTimeout(timer);
  }, []);

  const handleGoogleCallback = async (response: any) => {
    if (!response.credential) {
      toast({
        title: "Google login failed",
        description: "No credential received",
        variant: "destructive",
      });
      return;
    }

    try {
      setLoading(true);
      await googleLogin(response.credential);
      toast({
        title: "Welcome!",
        description: "Successfully logged in with Google",
      });
      navigate("/dashboard");
    } catch (err: any) {
      toast({
        title: "Google login failed",
        description: err.message,
        variant: "destructive",
      });
    } finally {
      setLoading(false);
    }
  };

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!email || !password) {
      toast({
        title: "Missing fields",
        description: "Please fill in all fields.",
        variant: "destructive",
      });
      return;
    }

    setLoading(true);
    try {
      const result = await login(email, password);

      if (result.otp_required) {
        setShowOtpInput(true);
        toast({
          title: "2FA Required",
          description: "Enter code from your authenticator app",
        });
        setLoading(false);
        return;
      }

      toast({
        title: "Welcome back!",
        description: `Logged in as ${email}`,
      });
      navigate("/dashboard");
    } catch (err: any) {
      toast({
        title: "Login failed",
        description: err.message,
        variant: "destructive",
      });
    } finally {
      setLoading(false);
    }
  };

  const handleVerifyOTP = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!otpCode || otpCode.length !== 6) {
      toast({
        title: "Invalid OTP",
        description: "Please enter 6-digit code",
        variant: "destructive",
      });
      return;
    }

    setLoading(true);
    try {
      await verifyOTP(otpCode);
      toast({
        title: "Success!",
        description: "Welcome back!",
      });
      navigate("/dashboard");
    } catch (err: any) {
      toast({
        title: "Invalid OTP",
        description: err.message,
        variant: "destructive",
      });
    } finally {
      setLoading(false);
    }
  };

  // OTP Screen
  if (showOtpInput) {
    return (
      <div className="min-h-screen flex items-center justify-center p-4 bg-background">
        <div className="w-full max-w-sm">
          <div className="flex flex-col items-center mb-8">
            <div className="w-12 h-12 rounded-xl bg-primary flex items-center justify-center mb-4">
              <BrainCircuit className="w-6 h-6 text-primary-foreground" />
            </div>
            <h1 className="text-xl font-semibold">Two-Factor Authentication</h1>
            <p className="text-sm text-muted-foreground mt-1">
              Enter your 6-digit code
            </p>
          </div>

          <div className="rounded-xl border border-border bg-card p-6 space-y-4">
            <form onSubmit={handleVerifyOTP} className="space-y-4">
              <input
                type="text"
                inputMode="numeric"
                maxLength={6}
                value={otpCode}
                onChange={(e) => setOtpCode(e.target.value.replace(/\D/g, ""))}
                placeholder="000000"
                className="w-full px-3 py-2.5 rounded-lg bg-input border border-border text-center text-2xl tracking-widest outline-none focus:ring-1 focus:ring-primary"
                autoFocus
              />
              <button
                type="submit"
                disabled={loading || otpCode.length !== 6}
                className="w-full py-2.5 rounded-lg bg-primary text-primary-foreground font-medium disabled:opacity-50"
              >
                {loading ? (
                  <Loader2 className="w-4 h-4 animate-spin mx-auto" />
                ) : (
                  "Verify"
                )}
              </button>
              <button
                type="button"
                onClick={() => {
                  setShowOtpInput(false);
                  setOtpCode("");
                }}
                className="w-full py-2.5 rounded-lg border border-border bg-secondary text-foreground font-medium"
              >
                Back to Login
              </button>
            </form>
          </div>
        </div>
      </div>
    );
  }

  // Main Login Screen
  return (
    <div className="min-h-screen flex items-center justify-center p-4 bg-background">
      <div className="w-full max-w-sm">
        <div className="flex flex-col items-center mb-8">
          <div className="w-12 h-12 rounded-xl bg-primary flex items-center justify-center mb-4">
            <BrainCircuit className="w-6 h-6 text-primary-foreground" />
          </div>
          <h1 className="text-xl font-semibold">Codebase RAG Assistant</h1>
          <p className="text-sm text-muted-foreground mt-1">
            Sign in to your account
          </p>
        </div>

        <div className="rounded-xl border border-border bg-card p-6 space-y-4">
          <form onSubmit={handleLogin} className="space-y-4">
            <div className="space-y-1.5">
              <label className="text-sm font-medium">Email</label>
              <input
                type="email"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="you@example.com"
                className="w-full px-3 py-2.5 rounded-lg bg-input border border-border outline-none focus:ring-1 focus:ring-primary"
                disabled={loading}
              />
            </div>

            <div className="space-y-1.5">
              <label className="text-sm font-medium">Password</label>
              <div className="relative">
                <input
                  type={showPassword ? "text" : "password"}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  className="w-full px-3 py-2.5 pr-10 rounded-lg bg-input border border-border outline-none focus:ring-1 focus:ring-primary"
                  disabled={loading}
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-muted-foreground"
                >
                  {showPassword ? (
                    <EyeOff className="w-4 h-4" />
                  ) : (
                    <Eye className="w-4 h-4" />
                  )}
                </button>
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full py-2.5 rounded-lg bg-primary text-primary-foreground font-medium disabled:opacity-50"
            >
              {loading ? (
                <Loader2 className="w-4 h-4 animate-spin mx-auto" />
              ) : (
                "Sign In"
              )}
            </button>
          </form>

          <div className="flex items-center gap-3">
            <div className="flex-1 h-px bg-border" />
            <span className="text-xs text-muted-foreground">or</span>
            <div className="flex-1 h-px bg-border" />
          </div>

          {/* Google Sign-In Button */}
          <div ref={googleButtonRef} className="w-full flex justify-center min-h-[40px]" />
        </div>

        <p className="text-center text-sm text-muted-foreground mt-5">
          Don't have an account?{" "}
          <Link
            to="/register"
            className="text-primary hover:text-primary/80 font-medium"
          >
            Create Account
          </Link>
        </p>
      </div>
    </div>
  );
};

export default Login;