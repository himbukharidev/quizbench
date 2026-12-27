import { memo, useCallback, useDeferredValue, useEffect, useMemo, useState, useTransition } from 'react';
import { Link } from 'react-router-dom';
import { ClassBadge } from '../components/ClassBadge';
import { EmptyState, ErrorPanel, LineSkeleton } from '../components/Feedback';
import { ArrowRightIcon, FileIcon, HistoryIcon, SearchIcon } from '../components/Icons';
import { useDocumentTitle } from '../hooks/useDocumentTitle';
import { api, friendlyError } from '../lib/api';
import { isAbortError } from '../lib/errors';
import { formatWhen } from '../lib/format';
import type { AttemptSummary } from '../lib/types';
import './HistoryPage.css';

type ClassFilter = 'all' | 'Top' | 'Average' | 'Fail';

const HistoryRow = memo(function HistoryRow({ attempt }: { attempt: AttemptSummary }) {
  return (
    <Link to={`/result/${attempt.attemptId}`} className="history-row">
      <span className="history-row__main">
        <span className="history-row__title">{attempt.quizTitle}</span>
        <span className="history-row__meta">
          {attempt.correctCount} correct, {attempt.wrongCount} missed. Submitted {formatWhen(attempt.submittedAt)}.
        </span>
      </span>
      <ClassBadge predictedClass={attempt.predictedClass} className="history-row__class" />
      <span className="history-row__score">{Math.round(attempt.scorePct)}%</span>
      <span className="history-row__go" aria-hidden="true">
        <ArrowRightIcon size={17} />
      </span>
    </Link>
  );
});

function HistorySkeleton() {
  return (
    <div className="history-list-skeleton" aria-busy="true" aria-label="Loading history">
      {[0, 1, 2, 3].map((row) => (
        <div className="history-list-skeleton__row" key={row}>
          <div className="history-list-skeleton__main">
            <LineSkeleton width={row % 2 === 0 ? '50%' : '38%'} height={18} />
            <LineSkeleton width="44%" height={12} />
          </div>
          <LineSkeleton width={78} height={24} />
          <LineSkeleton width={48} height={20} />
        </div>
      ))}
    </div>
  );
}

export default function HistoryPage() {
  useDocumentTitle('History — Quizbench');
  const [attempts, setAttempts] = useState<AttemptSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const [query, setQuery] = useState('');
  const [classFilter, setClassFilter] = useState<ClassFilter>('all');
  const deferredQuery = useDeferredValue(query);
  const [isPending, startTransition] = useTransition();

  useEffect(() => {
    const controller = new AbortController();
    let cancelled = false;
    setLoading(true);
    setError(null);
    api
      .listAttempts(undefined, controller.signal)
      .then((data) => {
        if (cancelled) return;
        setAttempts(data);
        setLoading(false);
      })
      .catch((loadError: unknown) => {
        if (cancelled || isAbortError(loadError)) return;
        setError(friendlyError(loadError));
        setLoading(false);
      });
    return () => {
      cancelled = true;
      controller.abort();
    };
  }, [reloadKey]);

  const averageScore = useMemo(() => {
    if (attempts.length === 0) return 0;
    let sum = 0;
    for (const attempt of attempts) sum += attempt.scorePct;
    return sum / attempts.length;
  }, [attempts]);

  const filtered = useMemo(() => {
    const needle = deferredQuery.trim().toLowerCase();
    return attempts.filter((attempt) => {
      if (classFilter !== 'all' && attempt.predictedClass !== classFilter) return false;
      if (needle && !attempt.quizTitle.toLowerCase().includes(needle)) return false;
      return true;
    });
  }, [attempts, classFilter, deferredQuery]);

  const handleClassFilter = useCallback((next: ClassFilter) => {
    startTransition(() => setClassFilter(next));
  }, []);

  const clearFilters = useCallback(() => {
    setQuery('');
    startTransition(() => setClassFilter('all'));
  }, []);

  return (
    <div className="history">
      <header className="page-head page-head--compact">
        <h1>History</h1>
        <p className="lede">Every submitted attempt, newest first.</p>
      </header>

      {!loading && !error && attempts.length > 0 && (
        <div className="history-summary">
          <span>
            <strong>{attempts.length}</strong> {attempts.length === 1 ? 'attempt' : 'attempts'}
          </span>
          <span>
            <strong>{Math.round(averageScore)}%</strong> average score
          </span>
        </div>
      )}

      {!loading && !error && attempts.length > 0 && (
        <div className="history-toolbar" role="search">
          <div className="search">
            <SearchIcon size={17} />
            <label htmlFor="history-search" className="sr-only">
              Search attempts by quiz title
            </label>
            <input
              id="history-search"
              className="input"
              type="search"
              placeholder="Search by quiz title"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              autoComplete="off"
            />
          </div>
          <div className="segmented" role="group" aria-label="Filter by predicted class">
            {(['all', 'Top', 'Average', 'Fail'] as ClassFilter[]).map((option) => (
              <button
                key={option}
                type="button"
                aria-pressed={classFilter === option}
                onClick={() => handleClassFilter(option)}
              >
                {option === 'all' ? 'All' : option}
              </button>
            ))}
          </div>
          <span className="history-count" aria-live="polite">
            Showing {filtered.length} of {attempts.length}
          </span>
        </div>
      )}

      {loading && <HistorySkeleton />}

      {!loading && error && (
        <ErrorPanel
          title="Your history did not load"
          message={error}
          onRetry={() => setReloadKey((key) => key + 1)}
        />
      )}

      {!loading && !error && attempts.length === 0 && (
        <EmptyState
          icon={<HistoryIcon size={24} />}
          title="No attempts yet"
          action={
            <Link to="/" className="btn btn--primary">
              Go to desk
            </Link>
          }
        >
          Take a quiz and your score, model read, and review will show up here.
        </EmptyState>
      )}

      {!loading && !error && attempts.length > 0 && filtered.length === 0 && (
        <EmptyState
          icon={<SearchIcon size={24} />}
          title="No attempts match"
          action={
            <button type="button" className="btn btn--ghost" onClick={clearFilters}>
              Clear filters
            </button>
          }
        >
          Try another quiz title or choose a different class.
        </EmptyState>
      )}

      {!loading && !error && filtered.length > 0 && (
        <div className={`history-list${isPending ? ' is-pending' : ''}`}>
          {filtered.map((attempt) => (
            <HistoryRow key={attempt.attemptId} attempt={attempt} />
          ))}
        </div>
      )}

      {!loading && !error && attempts.length > 0 && (
        <p className="history-foot">
          <FileIcon size={14} /> Results are saved on the server and stay here between visits.
        </p>
      )}
    </div>
  );
}
