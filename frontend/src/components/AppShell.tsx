import { Suspense } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { useSystemStatus } from '../context/SystemStatusContext';
import { initials } from '../lib/format';
import { PageLoader } from './Feedback';
import { CompassIcon, DeskIcon, HistoryIcon, LogOutIcon, NetworkIcon } from './Icons';
import { Logo } from './Logo';
import './AppShell.css';

function SystemChip() {
  const { status, model } = useSystemStatus();
  let title = 'Checking the model';
  let detail = 'Asking the backend how it feels.';

  if (status === 'ready') {
    title = 'Neural net ready';
    const layers = model?.hidden_layers;
    detail = layers && layers.length > 0 ? `Layers ${layers.join(', ')}` : 'Model loaded';
  } else if (status === 'ai_offline') {
    title = 'AI service offline';
    detail = 'Start the Python service on port 8000.';
  } else if (status === 'backend_offline') {
    title = 'Backend offline';
    detail = 'Start Spring Boot on port 8080.';
  }

  return (
    <div className={`system-chip system-chip--${status}`} role="status" aria-live="polite">
      <span className="status-dot" aria-hidden="true" />
      <span className="system-chip__text">
        <strong>{title}</strong>
        <span>{detail}</span>
      </span>
    </div>
  );
}

function navClass({ isActive }: { isActive: boolean }) {
  return `nav-link${isActive ? ' is-active' : ''}`;
}

function topNavClass({ isActive }: { isActive: boolean }) {
  return `topbar__link${isActive ? ' is-active' : ''}`;
}

export function AppShell() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    logout();
    navigate('/login', { replace: true });
  };

  const displayName = user?.displayName?.trim() || user?.username || 'Student';
  const handle = user?.displayName?.trim() ? `@${user.username}` : 'Student account';
  const avatarText = user ? initials(user) : '?';

  return (
    <div className="shell">
      <a className="skip-link" href="#main">
        Skip to content
      </a>

      <aside className="spine" aria-label="Sidebar">
        <Logo onInk />
        <nav className="nav" aria-label="Main">
          <NavLink to="/" end className={navClass}>
            <DeskIcon size={19} />
            Desk
          </NavLink>
          <NavLink to="/career" className={navClass}>
            <CompassIcon size={19} />
            Career
          </NavLink>
          <NavLink to="/history" className={navClass}>
            <HistoryIcon size={19} />
            History
          </NavLink>
          <NavLink to="/model" className={navClass}>
            <NetworkIcon size={19} />
            Model
          </NavLink>
        </nav>
        <div className="spine__foot">
          <SystemChip />
          <div className="profile">
            <span className="avatar" aria-hidden="true">
              {avatarText}
            </span>
            <span className="profile__meta">
              <span className="profile__name">{displayName}</span>
              <span className="profile__handle">{handle}</span>
            </span>
            <button
              type="button"
              className="profile__logout"
              onClick={handleLogout}
              aria-label="Log out"
              title="Log out"
            >
              <LogOutIcon size={17} />
            </button>
          </div>
        </div>
      </aside>

      <header className="topbar">
        <Logo onInk asLink={false} />
        <nav className="topbar__nav" aria-label="Main">
          <NavLink to="/" end className={topNavClass}>
            Desk
          </NavLink>
          <NavLink to="/career" className={topNavClass}>
            Career
          </NavLink>
          <NavLink to="/history" className={topNavClass}>
            History
          </NavLink>
          <NavLink to="/model" className={topNavClass}>
            Model
          </NavLink>
        </nav>
        <button
          type="button"
          className="topbar__logout"
          onClick={handleLogout}
          aria-label="Log out"
          title="Log out"
        >
          <LogOutIcon size={17} />
        </button>
      </header>

      <main id="main" className="main" tabIndex={-1}>
        <div className="page">
          <Suspense fallback={<PageLoader />}>
            <Outlet />
          </Suspense>
        </div>
      </main>
    </div>
  );
}
