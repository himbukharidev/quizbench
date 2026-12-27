import {
  memo,
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  useTransition,
} from 'react';
import { Link, useLocation, useParams } from 'react-router-dom';
import { ClozeText } from '../components/ClozeText';
import { DifficultyBadge } from '../components/Difficulty';
import {
  ArrowLeftIcon,
  CheckIcon,
  ChevronDownIcon,
  CloseIcon,
  NetworkIcon,
  RefreshIcon,
} from '../components/Icons';
import { ErrorPanel, LineSkeleton } from '../components/Feedback';
import { useDocumentTitle } from '../hooks/useDocumentTitle';
import { api, friendlyError } from '../lib/api';
import { isAbortError } from '../lib/errors';
import {
  CLASS_ORDER,
  buildFeatureReadout,
  classMeaning,
  classTone,
  formatDateTime,
  formatDuration,
} from '../lib/format';
import { cacheResult, resultCache } from '../lib/storage';
import type { AttemptResult, QuestionResult } from '../lib/types';
import './ResultPage.css';

const RADIUS = 54;
const CIRCUMFERENCE = 2 * Math.PI * RADIUS;
const OPTION_LETTERS = ['A', 'B', 'C', 'D', 'E', 'F'];
type ReviewFilter = 'all' | 'missed' | 'correct';

const ScoreRing = memo(function ScoreRing({ scorePct }: { scorePct: number }) {
  const clamped = Math.max(0, Math.min(100, scorePct));
  const offset = CIRCUMFERENCE * (1 - clamped / 100);
  const percentText = Math.round(clamped);
  return (
    <div className="ring-wrap" role="img" aria-label={`Score ${percentText} percent`}>
      <svg className="ring" viewBox="0 0 128 128" aria-hidden="true" focusable="false">
        <circle className="ring__track" cx="64" cy="64" r={RADIUS} fill="none" strokeWidth="10" />
        <circle
          className="ring__value"
          cx="64"
          cy="64"
          r={RADIUS}
          fill="none"
          strokeWidth="10"
          strokeDasharray={CIRCUMFERENCE}
          strokeDashoffset={offset}
        />
      </svg>
      <div className="ring-wrap__center" aria-hidden="true">
        <span className="ring-wrap__num">
          {percentText}
          <small>%</small>
        </span>
        <span className="ring-wrap__unit">score</span>
      </div>
    </div>
  );
});

const ReviewItem = memo(function ReviewItem({ item, number }: { item: QuestionResult; number: number }) {
  const status = item.correct ? 'correct' : 'wrong';
  const verdict = item.correct ? 'Correct' : item.selectedIndex === null ? 'Not answered' : 'Missed';

  return (
    <details className={`review-item review-item--${status}`}>
      <summary>
        <span className="review-status" aria-hidden="true">
          {item.correct ? <CheckIcon size={15} /> : <CloseIcon size={15} />}
        </span>
        <span className="review-item__summary-main">
          <span className="review-item__top">
            <span className="review-item__code">Q{String(number).padStart(2, '0')}</span>
            <DifficultyBadge difficulty={item.difficulty} />
          </span>
          <span className="review-item__question">
            <ClozeText text={item.question} />
          </span>
        </span>
        <span className="review-item__aside">
          <span className={`review-item__verdict review-item__verdict--${status}`}>{verdict}</span>
          <ChevronDownIcon size={18} className="review-item__chevron" />
        </span>
      </summary>
      <div className="review-item__body">
        <ul className="review-options">
          {item.options.map((option, index) => {
            const isCorrect = index === item.correctIndex;
            const isSelected = index === item.selectedIndex;
            const classes = ['review-option'];
            if (isCorrect) classes.push('is-correct-option');
            if (isSelected && !isCorrect) classes.push('is-wrong-option');
            let tag = '';
            if (isCorrect && isSelected) tag = 'Your answer, correct';
            else if (isCorrect) tag = 'Correct answer';
            else if (isSelected) tag = 'Your answer';
            return (
              <li key={index} className={classes.join(' ')}>
                <span className="review-option__mark" aria-hidden="true">
                  {OPTION_LETTERS[index] ?? index + 1}
                </span>
                <span className="review-option__text">{option}</span>
                {tag && (
                  <span className={`review-option__tag${isCorrect ? ' is-correct' : ' is-wrong'}`}>{tag}</span>
                )}
              </li>
            );
          })}
        </ul>
        {item.selectedIndex === null && (
          <p className="review-blank-note">
            You left this question blank. The answer is <strong>{item.answer}</strong>.
          </p>
        )}
        {item.sourceText && (
          <div className="review-source">
            <span className="review-source__label">From your notes</span>
            <p>{item.sourceText}</p>
          </div>
        )}
      </div>
    </details>
  );
});

function ResultSkeleton() {
  return (
    <div className="result" aria-busy="true" aria-label="Loading result">
      <LineSkeleton width={110} height={14} />
      <div style={{ height: 20 }} />
      <LineSkeleton width="40%" height={44} />
      <div style={{ height: 12 }} />
      <LineSkeleton width="55%" height={14} />
      <div style={{ height: 28 }} />
      <LineSkeleton width="100%" height={230} />
      <div style={{ height: 20 }} />
      <LineSkeleton width="100%" height={150} />
    </div>
  );
}

interface ResultLocationState {
  result?: AttemptResult;
}

export default function ResultPage() {
  const { attemptId: attemptIdParam } = useParams();
  const location = useLocation();
  const attemptId = Number(attemptIdParam);
  const validId = Number.isInteger(attemptId) && attemptId > 0;

  const locationResult = (location.state as ResultLocationState | null)?.result;
  const initialResult =
    validId && locationResult && locationResult.attemptId === attemptId
      ? locationResult
      : validId
        ? resultCache.get(attemptId) ?? null
        : null;

  const [result, setResult] = useState<AttemptResult | null>(initialResult);
  const [loading, setLoading] = useState(!initialResult && validId);
  const [error, setError] = useState<string | null>(validId ? null : 'That result link is not valid.');
  const [reloadKey, setReloadKey] = useState(0);
  const [filter, setFilter] = useState<ReviewFilter>('all');
  const [isPending, startTransition] = useTransition();
  const skipFetch = useRef(Boolean(initialResult));

  useDocumentTitle(result ? `${result.quizTitle} result — Quizbench` : 'Result — Quizbench');

  useEffect(() => {
    if (!validId) return;
    if (skipFetch.current) {
      skipFetch.current = false;
      return;
    }
    const controller = new AbortController();
    let cancelled = false;
    setLoading(true);
    setError(null);
    api
      .getAttempt(attemptId, controller.signal)
      .then((data) => {
        if (cancelled) return;
        cacheResult(data);
        setResult(data);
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
  }, [attemptId, validId, reloadKey]);

  const counts = useMemo(() => {
    if (!result) return { all: 0, correct: 0, missed: 0, unanswered: 0 };
    let correct = 0;
    let unanswered = 0;
    for (const item of result.results) {
      if (item.correct) correct += 1;
      if (item.selectedIndex === null) unanswered += 1;
    }
    return {
      all: result.results.length,
      correct,
      missed: result.results.length - correct,
      unanswered,
    };
  }, [result]);

  const probabilityRows = useMemo(() => {
    if (!result) return [];
    const probabilities = result.probabilities ?? {};
    return CLASS_ORDER.map((label) => ({
      label,
      value: probabilities[label] ?? 0,
    }));
  }, [result]);

  const featureRows = useMemo(() => (result ? buildFeatureReadout(result.features) : []), [result]);

  const filteredResults = useMemo(() => {
    if (!result) return [];
    if (filter === 'correct') return result.results.filter((item) => item.correct);
    if (filter === 'missed') return result.results.filter((item) => !item.correct);
    return result.results;
  }, [result, filter]);

  const numberById = useMemo(() => {
    const map = new Map<string, number>();
    result?.results.forEach((item, index) => map.set(item.questionId, index + 1));
    return map;
  }, [result]);

  const handleFilter = useCallback((next: ReviewFilter) => {
    startTransition(() => setFilter(next));
  }, []);

  if (loading) return <ResultSkeleton />;

  if (error || !result) {
    return (
      <div className="result">
        <Link to="/" className="back-link">
          <ArrowLeftIcon size={16} /> Back to desk
        </Link>
        <ErrorPanel
          title="This result could not be opened"
          message={error ?? 'Result not found.'}
          onRetry={validId ? () => setReloadKey((key) => key + 1) : undefined}
        />
      </div>
    );
  }

  const tone = classTone(result.predictedClass);
  const maxProbability = Math.max(0.0001, ...probabilityRows.map((row) => row.value));

  return (
    <div className="result">
      <Link to={`/quiz/${result.quizId}`} className="back-link">
        <ArrowLeftIcon size={16} /> Back to quiz
      </Link>

      <header className="result__head">
        <h1>Your result</h1>
        <p className="result__meta">
          {result.quizTitle}. Submitted {formatDateTime(result.submittedAt)}. Finished in{' '}
          {formatDuration(result.durationSec)}.
        </p>
      </header>

      <div className="result-grid">
        <section className="score-card" aria-label="Score summary">
          <ScoreRing scorePct={result.scorePct} />
          <div className="score-card__text">
            <p className="score-card__line">
              <strong>
                {result.correctCount} of {result.totalQuestions}
              </strong>{' '}
              correct
            </p>
            <dl className="score-stats">
              <div>
                <dt>Correct</dt>
                <dd>{result.correctCount}</dd>
              </div>
              <div>
                <dt>Missed</dt>
                <dd>{result.wrongCount}</dd>
              </div>
              <div>
                <dt>Unanswered</dt>
                <dd>{counts.unanswered}</dd>
              </div>
            </dl>
          </div>
        </section>

        <section className={`model-panel model-panel--${tone}`} aria-labelledby="model-title">
          <div className="model-panel__head">
            <NetworkIcon size={17} />
            <h2 id="model-title">Model read</h2>
          </div>
          <p className="model-panel__class">
            <span className={`tone-text tone-text--${tone}`}>{result.predictedClass}</span>
          </p>
          <p className="model-panel__meaning">{classMeaning(result.predictedClass)}</p>

          <div className="prob-list" aria-label="Class probabilities">
            {probabilityRows.map((row) => {
              const rowTone = classTone(row.label);
              const isPredicted = row.label === result.predictedClass;
              const pct = Math.max(0, Math.min(100, row.value * 100));
              return (
                <div className={`prob-row${isPredicted ? ' is-predicted' : ''}`} key={row.label}>
                  <div className="prob-row__top">
                    <span className="prob-row__name">{row.label}</span>
                    <span className="prob-row__pct">{pct < 0.1 ? '<0.1' : pct.toFixed(1)}%</span>
                  </div>
                  <div className="prob-bar" aria-hidden="true">
                    <span
                      className={`prob-bar__fill prob-bar__fill--${rowTone}`}
                      style={{ width: `${(row.value / maxProbability) * 100}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>

          <p className="model-panel__foot">
            The neural net reads 7 inputs: score, weighted score, accuracy on each difficulty, missed easy
            questions, and average time. Average time is measured on the server.
          </p>
        </section>
      </div>

      <section className="readout" aria-labelledby="readout-title">
        <div className="readout__head">
          <h2 id="readout-title">What the model saw</h2>
          <p>Seven features built from this attempt.</p>
        </div>
        <dl className="readout__grid">
          {featureRows.map((row) => (
            <div className="readout__item" key={row.key}>
              <dt>{row.label}</dt>
              <dd className="readout__value">{row.value}</dd>
              {row.note && <dd className="readout__note">{row.note}</dd>}
            </div>
          ))}
        </dl>
      </section>

      <section className="review" aria-labelledby="review-title">
        <div className="review__head">
          <div>
            <h2 id="review-title">Review answers</h2>
            <p>Open any question to see the correct answer and the line from your notes.</p>
          </div>
          <div className="segmented" role="group" aria-label="Filter answers">
            <button type="button" aria-pressed={filter === 'all'} onClick={() => handleFilter('all')}>
              All <span className="segmented__count">{counts.all}</span>
            </button>
            <button type="button" aria-pressed={filter === 'missed'} onClick={() => handleFilter('missed')}>
              Missed <span className="segmented__count">{counts.missed}</span>
            </button>
            <button type="button" aria-pressed={filter === 'correct'} onClick={() => handleFilter('correct')}>
              Correct <span className="segmented__count">{counts.correct}</span>
            </button>
          </div>
        </div>

        {filteredResults.length === 0 ? (
          <p className="review__empty">
            {filter === 'missed'
              ? 'Nothing missed. Every question is correct.'
              : 'No correct answers in this attempt yet.'}
          </p>
        ) : (
          <div className={`review-list${isPending ? ' is-pending' : ''}`}>
            {filteredResults.map((item) => (
              <ReviewItem key={item.questionId} item={item} number={numberById.get(item.questionId) ?? 1} />
            ))}
          </div>
        )}
      </section>

      <div className="result-actions">
        <Link to={`/quiz/${result.quizId}`} className="btn btn--primary">
          <RefreshIcon size={17} /> Take it again
        </Link>
        <Link to="/" className="btn btn--ghost">
          Back to desk
        </Link>
      </div>
    </div>
  );
}
