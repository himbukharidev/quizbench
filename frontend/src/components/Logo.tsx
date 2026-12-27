import { Link } from 'react-router-dom';

export function LogoMark({ size = 34 }: { size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 64 64"
      aria-hidden="true"
      focusable="false"
      className="logo__mark"
    >
      <rect width="64" height="64" rx="16" fill="#0B1B2B" />
      <circle cx="19" cy="20" r="7" fill="#2447F0" />
      <circle cx="45" cy="20" r="7" fill="none" stroke="#EEF1F5" strokeWidth="4" />
      <circle cx="19" cy="44" r="7" fill="none" stroke="#EEF1F5" strokeWidth="4" />
      <circle cx="45" cy="44" r="7" fill="#FF6B35" />
    </svg>
  );
}

interface LogoProps {
  onInk?: boolean;
  asLink?: boolean;
}

export function Logo({ onInk = false, asLink = true }: LogoProps) {
  const className = `logo${onInk ? ' logo--on-ink' : ''}`;
  const content = (
    <>
      <LogoMark />
      <span className="logo__word">Quizbench</span>
    </>
  );
  if (!asLink) return <span className={className}>{content}</span>;
  return (
    <Link to="/" className={className} aria-label="Quizbench home">
      {content}
    </Link>
  );
}
