import { useId, useState, type FormEvent } from 'react';
import { Navigate, useLocation, useNavigate } from 'react-router-dom';
import { Logo } from '../components/Logo';
import { useAuth } from '../context/AuthContext';
import { useToast } from '../context/ToastContext';
import { useDocumentTitle } from '../hooks/useDocumentTitle';
import { ApiError, friendlyError } from '../lib/api';
import { EyeIcon, EyeOffIcon } from '../components/Icons';
import './LoginPage.css';

type Mode = 'login' | 'register';

interface FieldErrors {
  username?: string;
  password?: string;
  displayName?: string;
}

const FILLED_BUBBLES: Record<number, number[]> = {
  0: [0, 3, 4, 7, 9],
  1: [1, 2, 5, 6, 8],
  2: [0, 2, 4, 5, 9],
  3: [1, 3, 6, 7, 8],
};

const SHEET_LETTERS = ['A', 'B', 'C', 'D'];
const SHEET_COLUMNS = Array.from({ length: 10 }, (_, index) => index);

function BubbleSheetArt() {
  return (
    <div className="bubble-sheet" aria-hidden="true">
      <div className="bubble-sheet__row bubble-sheet__row--numbers">
        <span className="bubble-sheet__letter" />
        {SHEET_COLUMNS.map((column) => (
          <span key={column} className="bubble-sheet__num">
            {String(column + 1).padStart(2, '0')}
          </span>
        ))}
      </div>
      {SHEET_LETTERS.map((letter, row) => (
        <div className="bubble-sheet__row" key={letter}>
          <span className="bubble-sheet__letter">{letter}</span>
          {SHEET_COLUMNS.map((column) => (
            <span
              key={column}
              className={`bubble${FILLED_BUBBLES[row]?.includes(column) ? ' is-filled' : ''}`}
            />
          ))}
        </div>
      ))}
    </div>
  );
}

export default function LoginPage() {
  const { status, login, register } = useAuth();
  const { toast } = useToast();
  const navigate = useNavigate();
  const location = useLocation();
  const fieldBase = useId();

  const [mode, setMode] = useState<Mode>('login');
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [displayName, setDisplayName] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [errors, setErrors] = useState<FieldErrors>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  useDocumentTitle(mode === 'login' ? 'Log in — Quizbench' : 'Create account — Quizbench');

  const rawFrom = (location.state as { from?: unknown } | null)?.from;
  const from = typeof rawFrom === 'string' && rawFrom.startsWith('/') && !rawFrom.startsWith('/login') ? rawFrom : '/';

  if (status === 'authenticated') {
    return <Navigate to={from} replace />;
  }

  const switchMode = () => {
    setMode((current) => (current === 'login' ? 'register' : 'login'));
    setErrors({});
    setFormError(null);
    setPassword('');
    setShowPassword(false);
  };

  const validate = (): FieldErrors => {
    const next: FieldErrors = {};
    const cleanUsername = username.trim();
    if (mode === 'login') {
      if (!cleanUsername) next.username = 'Enter your username.';
    } else {
      if (cleanUsername.length < 3 || cleanUsername.length > 30) {
        next.username = 'Use 3 to 30 characters.';
      } else if (!/^[A-Za-z0-9_.-]+$/.test(cleanUsername)) {
        next.username = 'Use only letters, numbers, dots, underscores, or hyphens.';
      }
    }
    if (!password) {
      next.password = 'Enter your password.';
    } else if (mode === 'register' && (password.length < 8 || password.length > 100)) {
      next.password = 'Use at least 8 characters.';
    }
    if (mode === 'register' && displayName.trim().length > 100) {
      next.displayName = 'Keep it under 100 characters.';
    }
    return next;
  };

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (submitting) return;
    const nextErrors = validate();
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) return;

    setFormError(null);
    setSubmitting(true);
    try {
      const cleanUsername = username.trim();
      if (mode === 'login') {
        await login(cleanUsername, password);
        toast('Welcome back.', 'success');
      } else {
        const cleanName = displayName.trim();
        await register({ username: cleanUsername, password, displayName: cleanName || undefined });
        toast('Account created. Your desk is ready.', 'success');
      }
      navigate(from, { replace: true });
    } catch (error) {
      if (error instanceof ApiError && error.details.length > 0) {
        const serverErrors: FieldErrors = {};
        for (const detail of error.details) {
          const key = detail.field?.split('.').pop();
          if ((key === 'username' || key === 'password' || key === 'displayName') && !serverErrors[key]) {
            serverErrors[key] = detail.message ?? 'Invalid value.';
          }
        }
        if (Object.keys(serverErrors).length > 0) setErrors(serverErrors);
      }
      setFormError(friendlyError(error));
      setSubmitting(false);
    }
  };

  const usernameId = `${fieldBase}-username`;
  const passwordId = `${fieldBase}-password`;
  const displayNameId = `${fieldBase}-display-name`;
  const isRegister = mode === 'register';

  return (
    <div className="auth">
      <section className="auth__art" aria-label="About Quizbench">
        <Logo onInk asLink={false} />
        <div className="auth__art-copy">
          <h1>
            Your notes,
            <br />
            turned into a real quiz.
          </h1>
          <p>
            Upload a study document, answer ten questions, and see your score plus how the model reads
            your attempt.
          </p>
        </div>
        <BubbleSheetArt />
        <p className="auth__art-note">
          Upload a document. Answer ten questions. Review what you missed.
        </p>
      </section>

      <section className="auth__form-side" aria-label={isRegister ? 'Create account' : 'Log in'}>
        <div className="auth-card">
          <h2>{isRegister ? 'Set up your desk' : 'Welcome back'}</h2>
          <p className="auth-card__sub">
            {isRegister
              ? 'One account keeps your quizzes and results together.'
              : 'Log in to pick up where you left off.'}
          </p>

          <form className="auth-form" onSubmit={handleSubmit} noValidate>
            {isRegister && (
              <div className="field">
                <label htmlFor={displayNameId}>
                  Display name <span className="field__optional">optional</span>
                </label>
                <input
                  id={displayNameId}
                  className="input"
                  name="name"
                  type="text"
                  autoComplete="name"
                  placeholder="What should we call you?"
                  value={displayName}
                  onChange={(event) => setDisplayName(event.target.value)}
                  aria-invalid={errors.displayName ? true : undefined}
                  aria-describedby={errors.displayName ? `${displayNameId}-error` : undefined}
                  maxLength={100}
                />
                {errors.displayName && (
                  <p id={`${displayNameId}-error`} className="field__error">
                    {errors.displayName}
                  </p>
                )}
              </div>
            )}

            <div className="field">
              <label htmlFor={usernameId}>Username</label>
              <input
                id={usernameId}
                className="input"
                name="username"
                type="text"
                autoComplete="username"
                autoCapitalize="none"
                spellCheck={false}
                placeholder={isRegister ? 'e.g. bilal_ml' : 'Your username'}
                value={username}
                onChange={(event) => setUsername(event.target.value)}
                aria-invalid={errors.username ? true : undefined}
                aria-describedby={errors.username ? `${usernameId}-error` : undefined}
                maxLength={30}
                required
              />
              {errors.username && (
                <p id={`${usernameId}-error`} className="field__error">
                  {errors.username}
                </p>
              )}
            </div>

            <div className="field">
              <label htmlFor={passwordId}>Password</label>
              <div className="password-field">
                <input
                  id={passwordId}
                  className="input password-field__input"
                  name="password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete={isRegister ? 'new-password' : 'current-password'}
                  placeholder={isRegister ? 'At least 8 characters' : 'Your password'}
                  value={password}
                  onChange={(event) => setPassword(event.target.value)}
                  aria-invalid={errors.password ? true : undefined}
                  aria-describedby={errors.password ? `${passwordId}-error` : undefined}
                  maxLength={100}
                  required
                />
                <button
                  type="button"
                  className="password-field__toggle"
                  onClick={() => setShowPassword((value) => !value)}
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                  aria-pressed={showPassword}
                >
                  {showPassword ? <EyeOffIcon size={18} /> : <EyeIcon size={18} />}
                </button>
              </div>
              {errors.password && (
                <p id={`${passwordId}-error`} className="field__error">
                  {errors.password}
                </p>
              )}
            </div>

            {formError && (
              <p className="form-alert" role="alert">
                {formError}
              </p>
            )}

            <button type="submit" className="btn btn--primary btn--lg btn--block auth-form__submit" disabled={submitting}>
              {submitting && <span className="spinner spinner--white" aria-hidden="true" />}
              {submitting ? (isRegister ? 'Creating your account…' : 'Logging in…') : isRegister ? 'Create account' : 'Log in'}
            </button>
          </form>

          <p className="auth-switch">
            {isRegister ? 'Already have an account?' : 'New here?'}{' '}
            <button type="button" className="text-button" onClick={switchMode}>
              {isRegister ? 'Log in' : 'Create an account'}
            </button>
          </p>
        </div>
      </section>
    </div>
  );
}
