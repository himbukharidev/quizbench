import { memo } from 'react';
import type { DifficultyMix } from '../lib/types';

export const DifficultyBadge = memo(function DifficultyBadge({
  difficulty,
  className = '',
}: {
  difficulty: string;
  className?: string;
}) {
  const key = difficulty.toLowerCase();
  const label = key === 'easy' ? 'Easy' : key === 'medium' ? 'Medium' : key === 'hard' ? 'Hard' : difficulty;
  return <span className={`badge badge--${key} ${className}`}>{label}</span>;
});

export const DifficultyMixBar = memo(function DifficultyMixBar({
  mix,
  className = '',
}: {
  mix: DifficultyMix;
  className?: string;
}) {
  const total = mix.hard + mix.medium + mix.easy;
  if (total === 0) return null;
  return (
    <div
      className={`mix-bar ${className}`}
      role="img"
      aria-label={`Difficulty mix: ${mix.hard} hard, ${mix.medium} medium, ${mix.easy} easy`}
    >
      {mix.hard > 0 && <span className="mix-bar__seg mix-bar__seg--hard" style={{ flexGrow: mix.hard }} />}
      {mix.medium > 0 && <span className="mix-bar__seg mix-bar__seg--medium" style={{ flexGrow: mix.medium }} />}
      {mix.easy > 0 && <span className="mix-bar__seg mix-bar__seg--easy" style={{ flexGrow: mix.easy }} />}
    </div>
  );
});

export const DifficultyMixLegend = memo(function DifficultyMixLegend({ mix }: { mix: DifficultyMix }) {
  return (
    <span className="mix-legend" aria-hidden="true">
      <span className="mix-legend__item">
        <i className="mix-dot mix-dot--hard" />
        {mix.hard} hard
      </span>
      <span className="mix-legend__item">
        <i className="mix-dot mix-dot--medium" />
        {mix.medium} medium
      </span>
      <span className="mix-legend__item">
        <i className="mix-dot mix-dot--easy" />
        {mix.easy} easy
      </span>
    </span>
  );
});

export function mixTotal(mix: DifficultyMix): number {
  return mix.hard + mix.medium + mix.easy;
}
