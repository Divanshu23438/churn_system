import React, { useState } from 'react';
import { api } from '../services/api';

interface LoginModalProps {
  onSuccess: (user: { username: string; role: string }) => void;
  sessionExpired?: boolean;
}

export const LoginModal: React.FC<LoginModalProps> = ({ onSuccess, sessionExpired = false }) => {
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!username.trim() || !password) {
      setError('Please enter both username and password.');
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const res = await api.login({ username: username.trim(), password });
      onSuccess(res.user);
    } catch (err: any) {
      setError(err?.message || 'Authentication failed. Please check your credentials.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center bg-black/50 backdrop-blur-sm p-4">
      <div className="w-full max-w-md bg-surface-container-lowest border border-surface-variant rounded-xl shadow-2xl overflow-hidden">
        {/* Header */}
        <div className="px-6 py-5 border-b border-surface-variant bg-surface-container-low flex items-center gap-3">
          <div className="w-9 h-9 rounded-lg bg-primary flex items-center justify-center shrink-0">
            <span className="material-symbols-outlined text-on-primary text-[20px]">lock</span>
          </div>
          <div>
            <h2 className="font-headline-sm text-headline-sm font-bold text-on-surface leading-tight">
              TeleGuard Enterprise Sign In
            </h2>
            <p className="text-[12px] text-secondary mt-0.5">
              Authenticate to access churn analytics and prediction APIs
            </p>
          </div>
        </div>

        {/* Form Body */}
        <form onSubmit={handleSubmit} className="p-6 flex flex-col gap-4">
          {sessionExpired && !error && (
            <div className="px-3.5 py-2.5 rounded-lg bg-amber-50 dark:bg-amber-950/40 border border-amber-300 dark:border-amber-800 text-amber-900 dark:text-amber-200 text-[12px] flex items-center gap-2">
              <span className="material-symbols-outlined text-[18px] shrink-0">schedule</span>
              <span>Your session has expired or was signed out. Please sign in again.</span>
            </div>
          )}

          {error && (
            <div className="px-3.5 py-2.5 rounded-lg bg-red-50 dark:bg-red-950/40 border border-red-200 dark:border-red-900 text-red-800 dark:text-red-200 text-[12px] flex items-start gap-2">
              <span className="material-symbols-outlined text-[18px] text-primary shrink-0">error</span>
              <span>{error}</span>
            </div>
          )}

          <div className="flex flex-col gap-1.5">
            <label htmlFor="teleguard-username" className="text-[12px] font-semibold text-on-surface">
              Username
            </label>
            <input
              id="teleguard-username"
              type="text"
              autoComplete="username"
              autoFocus
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              placeholder="Enter administrator username"
              disabled={loading}
              className="w-full h-10 px-3 rounded-lg bg-surface-container-lowest border border-surface-variant text-[13px] text-on-surface placeholder:text-secondary focus:outline-none focus:border-primary transition-colors"
            />
          </div>

          <div className="flex flex-col gap-1.5">
            <label htmlFor="teleguard-password" className="text-[12px] font-semibold text-on-surface">
              Password
            </label>
            <div className="relative">
              <input
                id="teleguard-password"
                type={showPassword ? 'text' : 'password'}
                autoComplete="current-password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Enter password"
                disabled={loading}
                className="w-full h-10 pl-3 pr-10 rounded-lg bg-surface-container-lowest border border-surface-variant text-[13px] text-on-surface placeholder:text-secondary focus:outline-none focus:border-primary transition-colors"
              />
              <button
                type="button"
                onClick={() => setShowPassword((prev) => !prev)}
                aria-label={showPassword ? 'Hide password' : 'Show password'}
                className="absolute right-2.5 top-1/2 -translate-y-1/2 text-secondary hover:text-on-surface transition-colors"
              >
                <span className="material-symbols-outlined text-[18px]">
                  {showPassword ? 'visibility_off' : 'visibility'}
                </span>
              </button>
            </div>
          </div>

          <button
            type="submit"
            disabled={loading}
            className="mt-1 h-10 w-full rounded-lg bg-primary text-on-primary font-semibold text-[13px] hover:bg-[#93000D] disabled:opacity-60 disabled:cursor-not-allowed transition-colors flex items-center justify-center gap-2"
          >
            {loading ? (
              <>
                <span className="w-4 h-4 border-2 border-white/40 border-t-white rounded-full animate-spin" />
                <span>Signing in...</span>
              </>
            ) : (
              <>
                <span className="material-symbols-outlined text-[18px]">login</span>
                <span>Sign In</span>
              </>
            )}
          </button>
        </form>
      </div>
    </div>
  );
};
