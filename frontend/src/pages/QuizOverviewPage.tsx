import { useCallback, useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ArrowLeftIcon, ArrowRightIcon, CheckIcon } from '../components/Icons';
import { ClassBadge } from '../components/ClassBadge';
import { DifficultyMixBar, DifficultyMixLegend } from '../components/Difficulty';
import { ErrorPanel, LineSkeleton, Spinner } from '../components/Feedback';
import { useDocumentTitle } from '../hooks/useDocumentTitle';
import { api, friendlyError } from '../lib/api';
import { saveAttemptSession } from '../lib/attemptSession';
import { isAbortError } from '../lib/errors';
import { formatDateTime, formatWhen } from '../lib/format';
import type { AttemptSummary, QuizPublic } from '../lib/types';
import './QuizOverviewPage.css';

interface OverviewState {
  loading: boolean;
  error: string | null;
  quiz: QuizPublic | null;
  attempts: AttemptSummary[];
}

function OverviewSkeleton() {
  return (
    <div className="overview" aria-busy="true" aria-label="Loading quiz">
      <LineSkeleton width={120} height={14} />
      <div style={{ height: 22 }} />
      <LineSkeleton width="62%" height={42} />
      <div style={{ height: 12 }} />
      <LineSkeleton width="36%" height={14} />
      <div style={{ height: 28 }} />
      <LineSkeleton width="100%" height={300} />
    </div>
  );
}

export default function QuizOverviewPage() {
  const { quizId: quizIdParam } = useParams();
  const navigate = useNavigate();
  const quizId = Number(quizIdParam);
  const validId = Number.isInteger(quizId) && quizId > 0;

  const [state, setState] = useState<OverviewState>({
    loading: true,
    error: null,
    quiz: null,
    attempts: [],
  });
  const [reloadKey, setReloadKey] = useState(0);
  const [starting, setStarting] = useState(false);
  const [startError, setStartError] = useState<string | null>(null);

  useDocumentTitle(state.quiz ? `${state.quiz.title} — Quizbench` : 'Quiz — Quizbench');

  useEffect(() => {
    if (!validId) {
      setState({ loading: false, error: 'That quiz link is not valid.', quiz: null, attempts: [] });
      return;
    }
    const controller = new AbortController();
    let cancelled = false;
    setState((prev) => ({ ...prev, loading: true, error: null }));
    Promise.all([api.getQuiz(quizId, controller.signal), api.listAttempts(quizId, controller.signal)])
      .then(([quiz, attempts]) => {
        if (cancelled) return;
        setState({ loading: false, error: null, quiz, attempts });
      })
      .catch((loadError: unknown) => {
        if (cancelled || isAbortError(loadError)) return;
        setState({ loading: false, error: friendlyError(loadError), quiz: null, attempts: [] });
      });
    return () => {
      cancelled = true;
      controller.abort();
    };
  }, [quizId, validId, reloadKey]);

  const handleStart = useCallback(async () => {
    if (!state.quiz || starting) return;
    setStarting(true);
    setStartError(null);
    try {
      const attempt = await api.startAttempt(state.quiz.id);
      saveAttemptSession({
        attemptId: attempt.attemptId,
        quizId: attempt.quizId,
        title: attempt.title,
        questions: attempt.questions,
        startedAtLocalMs: Date.now(),
        startedAtServer: attempt.startedAt,
        answers: {},
        current: 0,
      });
      navigate(`/attempt/${attempt.attemptId}`);
    } catch (startFailure) {
      setStartError(friendlyError(startFailure));
      setStarting(false);
    }
  }, [navigate, starting, state.quiz]);

  if (state.loading) return <OverviewSkeleton />;

  if (state.error || !state.quiz) {
    return (
      <div className="overview">
        <Link to="/" className="back-link">
          <ArrowLeftIcon size={16} /> Back to desk
        </Link>
        <ErrorPanel
          title="This quiz could not be opened"
          message={state.error ?? 'Quiz not found.'}
          onRetry={validId ? () => setReloadKey((key) => key + 1) : undefined}
        />
      </div>
    );
  }

  const quiz = state.quiz;

  return (
    <div className="overview">
      <Link to="/" className="back-link">
        <ArrowLeftIcon size={16} /> Back to desk
      </Link>

      <header className="overview__head">
        <h1>{quiz.title}</h1>
        <p className="overview__meta">
          {quiz.questionCount} questions, created {formatDateTime(quiz.createdAt)}
        </p>
      </header>

      <section className="overview-card" aria-labelledby="overview-mix-title">
        <div className="overview-mix">
          <h2 id="overview-mix-title">Difficulty mix</h2>
          <DifficultyMixBar mix={quiz.difficultyMix} className="mix-bar--lg" />
          <DifficultyMixLegend mix={quiz.difficultyMix} />
        </div>

        <ol className="overview-rules">
          <li>
            <span className="overview-rules__icon" aria-hidden="true">
              <CheckIcon size={16} />
            </span>
            <span>
              <strong>One question at a time.</strong> Move back and forth and change answers before you
              submit.
            </span>
          </li>
          <li>
            <span className="overview-rules__icon" aria-hidden="true">
              <CheckIcon size={16} />
            </span>
            <span>
              <strong>The timer starts on the server</strong> when you press Start quiz and stops when you
              submit. It keeps running if you leave this page.
            </span>
          </li>
          <li>
            <span className="overview-rules__icon" aria-hidden="true">
              <CheckIcon size={16} />
            </span>
            <span>
              <strong>No answers are shown yet.</strong> After you submit you get the score, correct answers,
              and lines from your notes.
            </span>
          </li>
        </ol>

        {startError && (
          <p className="form-alert" role="alert">
            {startError}
          </p>
        )}

        <div className="overview-card__foot">
          <button
            type="button"
            className="btn btn--primary btn--lg"
            onClick={() => void handleStart()}
            disabled={starting}
          >
            {starting ? (
              <>
                <Spinner light /> Getting your quiz ready…
              </>
            ) : (
              <>
                Start quiz <ArrowRightIcon size={18} />
              </>
            )}
          </button>
          <span className="overview-card__note">The attempt is created when you press start.</span>
        </div>
      </section>

      {state.attempts.length > 0 && (
        <section className="past-attempts" aria-labelledby="past-title">
          <h2 id="past-title">Past attempts</h2>
          <ul className="past-list">
            {state.attempts.map((attempt) => (
              <li key={attempt.attemptId}>
                <Link to={`/result/${attempt.attemptId}`} className="past-row">
                  <span className="past-row__score">{Math.round(attempt.scorePct)}%</span>
                  <ClassBadge predictedClass={attempt.predictedClass} />
                  <span className="past-row__date">{formatWhen(attempt.submittedAt)}</span>
                  <span className="past-row__go">
                    Review <ArrowRightIcon size={15} />
                  </span>
                </Link>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
