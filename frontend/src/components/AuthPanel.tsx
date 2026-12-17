import { useState } from 'react';
import { X } from 'lucide-react';
import { loginAccount, registerAccount } from '../services/api';
import type { AuthTokenResponse } from '../types/api';

interface AuthPanelProps {
  onClose: () => void;
  onAuthenticated: (auth: AuthTokenResponse) => void;
}

const LANGUAGES = [
  { code: 'en', label: 'English' },
  { code: 'ta', label: 'Tamil (தமிழ்)' },
  { code: 'te', label: 'Telugu (తెలుగు)' },
  { code: 'kn', label: 'Kannada (ಕನ್ನಡ)' },
  { code: 'ml', label: 'Malayalam (മലയാളം)' },
  { code: 'hi', label: 'Hindi (हिन्दी)' },
  { code: 'mr', label: 'Marathi (मराठी)' },
  { code: 'gu', label: 'Gujarati (ગુજરાતી)' },
  { code: 'bn', label: 'Bengali (বাংলা)' },
  { code: 'pa', label: 'Punjabi (ਪੰਜਾਬੀ)' },
  { code: 'or', label: 'Odia (ଓଡ଼ିଆ)' },
  { code: 'as', label: 'Assamese (অসমীয়া)' },
];

export function AuthPanel({ onClose, onAuthenticated }: AuthPanelProps) {
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [preferredLanguage, setPreferredLanguage] = useState('ta');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const result =
        mode === 'login'
          ? await loginAccount({ email, password })
          : await registerAccount({
              email,
              password,
              full_name: fullName,
              preferred_language: preferredLanguage,
            });
      onAuthenticated(result);
      onClose();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : 'Authentication failed.');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="fixed inset-0 z-[1000] flex items-center justify-center bg-black/40 p-4">
      <div className="w-full max-w-md rounded-xl border border-[#D8D5C9] bg-white shadow-xl">
        <div className="flex items-center justify-between border-b border-[#E7E4DA] px-5 py-3.5">
          <div>
            <h2 className="text-base font-semibold text-[#1A241E]">
              {mode === 'login' ? 'Sign In to AgriSentinel' : 'Create Farmer Account'}
            </h2>
            <p className="text-xs text-[#55635A]">
              Saved farmland boundaries are private to your account.
            </p>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1 text-[#55635A] hover:bg-[#F2F0E8]"
            aria-label="Close"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4 p-5">
          {error && (
            <div className="rounded-lg border border-[#E2B4A8] bg-[#FDF2EF] px-3 py-2 text-xs text-[#8F2D19]">
              {error}
            </div>
          )}

          {mode === 'register' && (
            <>
              <div>
                <label className="block text-xs font-medium text-[#3C4A41] mb-1">Full Name</label>
                <input
                  type="text"
                  required
                  minLength={2}
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                  placeholder="e.g., Murugan S"
                  className="w-full rounded-lg border border-[#D0CCC0] px-3 py-2 text-sm focus:border-[#224C37] focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-medium text-[#3C4A41] mb-1">
                  Preferred Language
                </label>
                <select
                  value={preferredLanguage}
                  onChange={(e) => setPreferredLanguage(e.target.value)}
                  className="w-full rounded-lg border border-[#D0CCC0] bg-white px-3 py-2 text-sm focus:border-[#224C37] focus:outline-none"
                >
                  {LANGUAGES.map((lang) => (
                    <option key={lang.code} value={lang.code}>
                      {lang.label}
                    </option>
                  ))}
                </select>
              </div>
            </>
          )}

          <div>
            <label className="block text-xs font-medium text-[#3C4A41] mb-1">Email</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="farmer@example.com"
              className="w-full rounded-lg border border-[#D0CCC0] px-3 py-2 text-sm focus:border-[#224C37] focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-medium text-[#3C4A41] mb-1">
              Password {mode === 'register' ? '(min 8 characters)' : ''}
            </label>
            <input
              type="password"
              required
              minLength={8}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full rounded-lg border border-[#D0CCC0] px-3 py-2 text-sm focus:border-[#224C37] focus:outline-none"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-lg bg-[#224C37] px-4 py-2 text-sm font-medium text-white hover:bg-[#193A29] disabled:opacity-60"
          >
            {submitting
              ? 'Processing...'
              : mode === 'login'
                ? 'Sign In'
                : 'Create Account'}
          </button>

          <div className="text-center text-xs text-[#55635A]">
            {mode === 'login' ? (
              <>
                New to AgriSentinel?{' '}
                <button
                  type="button"
                  onClick={() => {
                    setMode('register');
                    setError(null);
                  }}
                  className="font-semibold text-[#224C37] hover:underline"
                >
                  Create an account
                </button>
              </>
            ) : (
              <>
                Already registered?{' '}
                <button
                  type="button"
                  onClick={() => {
                    setMode('login');
                    setError(null);
                  }}
                  className="font-semibold text-[#224C37] hover:underline"
                >
                  Sign in
                </button>
              </>
            )}
          </div>
        </form>
      </div>
    </div>
  );
}
