import type { AttemptFeatures, PredictedClass } from './types';

const timeFormatter = new Intl.DateTimeFormat(undefined, {
  hour: 'numeric',
  minute: '2-digit',
});

const dayFormatter = new Intl.DateTimeFormat(undefined, {
  month: 'short',
  day: 'numeric',
});

const fullFormatter = new Intl.DateTimeFormat(undefined, {
  month: 'short',
  day: 'numeric',
  year: 'numeric',
  hour: 'numeric',
  minute: '2-digit',
});

function isSameDay(a: Date, b: Date): boolean {
  return (
    a.getFullYear() === b.getFullYear() &&
    a.getMonth() === b.getMonth() &&
    a.getDate() === b.getDate()
  );
}

export function formatWhen(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return '';
  const now = new Date();
  if (isSameDay(date, now)) return `Today, ${timeFormatter.format(date)}`;
  const yesterday = new Date(now);
  yesterday.setDate(now.getDate() - 1);
  if (isSameDay(date, yesterday)) return `Yesterday, ${timeFormatter.format(date)}`;
  if (date.getFullYear() === now.getFullYear()) return dayFormatter.format(date);
  return fullFormatter.format(date);
}

export function formatDateTime(iso: string): string {
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return '';
  return fullFormatter.format(date);
}

export function formatClock(totalSeconds: number): string {
  const safe = Math.max(0, Math.floor(totalSeconds));
  const hours = Math.floor(safe / 3600);
  const minutes = Math.floor((safe % 3600) / 60);
  const seconds = safe % 60;
  if (hours > 0) {
    return `${hours}:${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`;
  }
  return `${minutes}:${String(seconds).padStart(2, '0')}`;
}

export function formatDuration(seconds: number): string {
  if (!Number.isFinite(seconds) || seconds < 0) return '0s';
  if (seconds < 60) return `${seconds.toFixed(1)}s`;
  const minutes = Math.floor(seconds / 60);
  const rest = Math.round(seconds % 60);
  if (minutes >= 60) {
    const hours = Math.floor(minutes / 60);
    return `${hours}h ${minutes % 60}m`;
  }
  return `${minutes}m ${rest}s`;
}

export function formatPercent(value: number, digits = 0): string {
  if (!Number.isFinite(value)) return '0%';
  return `${value.toFixed(digits)}%`;
}

export function formatSeconds(value: number): string {
  if (!Number.isFinite(value)) return '0 s';
  if (value >= 10) return `${value.toFixed(1)} s`;
  return `${value.toFixed(2)} s`;
}

export function classTone(predictedClass: string): 'top' | 'average' | 'fail' | 'neutral' {
  const key = predictedClass.toLowerCase();
  if (key === 'top') return 'top';
  if (key === 'average') return 'average';
  if (key === 'fail') return 'fail';
  return 'neutral';
}

export function classMeaning(predictedClass: string): string {
  const tone = classTone(predictedClass);
  if (tone === 'top') return 'Strong accuracy and pace across the quiz.';
  if (tone === 'average') return 'Solid base. A little more accuracy or speed moves you up.';
  if (tone === 'fail') return 'The model sees gaps worth another review pass.';
  return 'Prediction from your attempt.';
}

export function initials(user: { displayName: string | null; username: string }): string {
  const source = (user.displayName || user.username || '?').trim();
  const parts = source.split(/\s+/).filter(Boolean);
  if (parts.length >= 2) return (parts[0][0] + parts[1][0]).toUpperCase();
  return source.slice(0, 2).toUpperCase();
}

export interface FeatureReadout {
  key: string;
  label: string;
  value: string;
  note?: string;
}

export function buildFeatureReadout(features: AttemptFeatures): FeatureReadout[] {
  const rows: FeatureReadout[] = [];
  const push = (key: string, label: string, value: string, note?: string) => {
    rows.push({ key, label, value, note });
  };

  if (typeof features.score_pct === 'number') {
    push('score_pct', 'Score', formatPercent(features.score_pct, 0));
  }
  if (typeof features.weighted_score === 'number') {
    push(
      'weighted_score',
      'Weighted score',
      features.weighted_score.toFixed(2),
      'Easy 1, medium 2, hard 3',
    );
  }
  if (typeof features.easy_accuracy === 'number') {
    push('easy_accuracy', 'Easy accuracy', formatPercent(features.easy_accuracy * 100, 0));
  }
  if (typeof features.medium_accuracy === 'number') {
    push('medium_accuracy', 'Medium accuracy', formatPercent(features.medium_accuracy * 100, 0));
  }
  if (typeof features.hard_accuracy === 'number') {
    push('hard_accuracy', 'Hard accuracy', formatPercent(features.hard_accuracy * 100, 0));
  }
  if (typeof features.missed_easy === 'number') {
    push('missed_easy', 'Missed easy questions', String(features.missed_easy));
  }
  if (typeof features.avg_time_sec === 'number') {
    push(
      'avg_time_sec',
      'Avg time per question',
      formatSeconds(features.avg_time_sec),
      'Measured on the server',
    );
  }
  return rows;
}

export const CLASS_ORDER: PredictedClass[] = ['Fail', 'Average', 'Top'];
