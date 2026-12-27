import {
  memo,
  useCallback,
  useEffect,
  useMemo,
  useReducer,
  useState,
} from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { ClozeText } from '../components/ClozeText';
import { ConfirmDialog } from '../components/ConfirmDialog';
import { DifficultyBadge } from '../components/Difficulty';
import { EmptyState } from '../components/Feedback';
import {
  ArrowLeftIcon,
  ArrowRightIcon,
  CheckIcon,
  ClockIcon,
  FileIcon,
} from '../components/Icons';
import { Logo } from '../components/Logo';
import { useDocumentTitle } from '../hooks/useDocumentTitle';
import { useElapsedSeconds } from '../hooks/useElapsedSeconds';
import { api, friendlyError } from '../lib/api';
import {
  loadAttemptSession,
  removeAttemptSession,
  saveAttemptSession,
  type AttemptSession,
} from '../lib/attemptSession';
import { formatClock } from '../lib/format';
import { cacheResult } from '../lib/storage';
import type { PublicQuestion } from '../lib/types';
import './AttemptPage.css';

interface AttemptState {
  answers: Record<string, number>;
  current: number;
  submitting: boolean;
  error: string | null;
}

type AttemptAction =
  | { type: 'select'; questionId: string; optionIndex: number }
  | { type: 'go'; index: number; total: number }
  | { type: 'submit_start' }
  | { type: 'submit_error'; message: string }
  | { type: 'submit_reset' };

function attemptReducer(state: AttemptState, action: AttemptAction): AttemptState {
  switch (action.type) {
    case 'select': {
      if (state.answers[action.questionId] === action.optionIndex) {
        const next = { ...state.answers };
        delete next[action.questionId];
        return { ...state, answers: next };
      }
      return { ...state, answers: { ...state.answers, [action.questionId]: action.optionIndex } };
    }
    case 'go': {
      const index = Math.max(0, Math.min(action.total - 1, action.index));
      if (index === state.current) return state;
      return { ...state, current: index };
    }
    case 'submit_start':
      return { ...state, submitting: true, error: null };
    case 'submit_error':
      return { ...state, submitting: false, error: action.message };
    case 'submit_reset':
      return { ...state, submitting: false, error: null };
    default:
      return state;
  }
}

const ElapsedClock = memo(function ElapsedClock({ startedAtMs }: { startedAtMs: number }) {
  const seconds = useElapsedSeconds(startedAtMs);
  return (
    <span className="timer" role="timer" aria-label={`Elapsed time ${formatClock(seconds)}`}>
      <ClockIcon size={16} />
      <span className="timer__value">{formatClock(seconds)}</span>
      <span className="timer__label">elapsed</span>
    </span>
  );
});

const LETTERS = ['A', 'B', 'C', 'D', 'E', 'F'];

const OptionButton = memo(function OptionButton({
  index,
  text,
  selected,
  disabled,
  onSelect,
}: {
  index: number;
  text: string;
  selected: boolean;
  disabled: boolean;
  onSelect: (index: number) => void;
}) {
  return (
    <button
      type="button"
      role="radio"
      aria-checked={selected}
      className={`option${selected ? ' is-selected' : ''}`}
      disabled={disabled}
      onClick={() => onSelect(index)}
    >
      <span className="option__letter" aria-hidden="true">
        {LETTERS[index] ?? index + 1}
      </span>
      <span className="option__text">{text}</span>
      <span className="option__check" aria-hidden="true">
        {selected && <CheckIcon size={18} />}
      </span>
    </button>
  );
});

const QuestionCard = memo(function QuestionCard({
  question,
  number,
  total,
  selectedIndex,
  disabled,
  onSelect,
}: {
  question: PublicQuestion;
  number: number;
  total: number;
  selectedIndex: number | null;
  disabled: boolean;
  onSelect: (optionIndex: number) => void;
}) {
  return (
    <article className="question-card" aria-labelledby="question-heading">
      <div className="question-card__head">
        <span className="question-count">
          Question {number} of {total}
        </span>
        <DifficultyBadge difficulty={question.difficulty} />
      </div>
      <h1 className="question-text" id="question-heading">
        <ClozeText text={question.question} />
      </h1>
      <div className="options" role="radiogroup" aria-labelledby="question-heading">
        {question.options.map((option, index) => (
          <OptionButton
            key={`${question.questionId}-${index}`}
            index={index}
            text={option}
            selected={selectedIndex === index}
            disabled={disabled}
            onSelect={onSelect}
          />
        ))}
      </div>
      <p className="question-hint">
        <span>Click a chosen answer again to clear it.</span>
        <span>
          Keys: <kbd>1</kbd> to <kbd>4</kbd> choose, <kbd>â†</kbd> <kbd>â†’</kbd> move.
        </span>
      </p>
    </article>
  );
});

const AnswerSheet = memo(function AnswerSheet({
  questions,
  answers,
  current,
  onJump,
  onSubmit,
  disabled,
}: {
  questions: PublicQuestion[];
  answers: Record<string, number>;
  current: number;
  onJump: (index: number) => void;
  onSubmit: () => void;
  disabled: boolean;
}) {
  let answeredCount = 0;
  for (const question of questions) {
    if (answers[question.questionId] !== undefined) answeredCount += 1;
  }

  return (
    <aside className="answer-sheet" aria-label="Answer sheet">
      <div className="answer-sheet__head">
        <h2>Answer sheet</h2>
        <span className="answer-sheet__count">
          {answeredCount} of {questions.length} answered
        </span>
      </div>
      <div className="sheet-grid">
        {questions.map((question, index) => {
          const answered = answers[question.questionId] !== undefined;
          const isCurrent = index === current;
          return (
            <button
              key={question.questionId}
              type="button"
              className={`sheet-cell${answered ? ' is-answered' : ''}${isCurrent ? ' is-current' : ''}`}
              onClick={() => onJump(index)}
              disabled={disabled}
              aria-label={`Question ${index + 1}, ${answered ? 'answered' : 'not answered'}${isCurrent ? ', current' : ''}`}
              aria-current={isCurrent ? 'step' : undefined}
            >
              {index + 1}
            </button>
          );
        })}
      </div>
      <button type="button" className="btn btn--ink sheet-submit" onClick={onSubmit} disabled={disabled}>
        Review &amp; submit
      </button>
      <p className="answer-sheet__note">Unanswered questions count as wrong.</p>
    </aside>
  );
});

export default function AttemptPage() {
  const { attemptId: attemptIdParam } = useParams();
  const attemptId = Number(attemptIdParam);
  const validId = Number.isInteger(attemptId) && attemptId > 0;
  const navigate = useNavigate();

  const [session] = useState<AttemptSession | null>(() =>
    validId ? loadAttemptSession(attemptId) : null,
  );
  const [state, dispatch] = useReducer(
    attemptReducer,
    session,
    (initial): AttemptState => ({
      answers: initial?.answers ?? {},
      current: initial?.current ?? 0,
      submitting: false,
      error: null,
    }),
  );
  const [submitOpen, setSubmitOpen] = useState(false);
  const [leaveOpen, setLeaveOpen] = useState(false);

  useDocumentTitle(session ? `${session.title} â€” Quizbench` : 'Attempt â€” Quizbench');

  useEffect(() => {
    if (!session) return;
    saveAttemptSession({
      ...session,
      answers: state.answers,
      current: state.current,
    });
  }, [session, state.answers, state.current]);

  useEffect(() => {
    if (!session) return;
    const handleBeforeUnload = (event: BeforeUnloadEvent) => {
      event.preventDefault();
      event.returnValue = '';
    };
    window.addEventListener('beforeunload', handleBeforeUnload);
    return () => window.removeEventListener('beforeunload', handleBeforeUnload);
  }, [session]);

  const total = session?.questions.length ?? 0;
  const currentQuestion = session
    ? session.questions[Math.min(state.current, total - 1)] ?? session.questions[0]
    : null;
  const currentId = currentQuestion?.questionId;

  useEffect(() => {
    if (!session) return;
    window.scrollTo(0, 0);
  }, [session, state.current]);

  const goTo = useCallback(
    (index: number) => dispatch({ type: 'go', index, total }),
    [total],
  );

  const selectOption = useCallback(
    (optionIndex: number) => {
      if (!currentId) return;
      dispatch({ type: 'select', questionId: currentId, optionIndex });
    },
    [currentId],
  );

  const unansweredCount = useMemo(() => {
    if (!session) return 0;
    let count = 0;
    for (const question of session.questions) {
      if (state.answers[question.questionId] === undefined) count += 1;
    }
    return count;
  }, [session, state.answers]);

  const openSubmit = useCallback(() => {
    dispatch({ type: 'submit_reset' });
    setSubmitOpen(true);
  }, []);

  const closeSubmit = useCallback(() => {
    setSubmitOpen(false);
    dispatch({ type: 'submit_reset' });
  }, []);

  const openLeave = useCallback(() => setLeaveOpen(true), []);
  const closeLeave = useCallback(() => setLeaveOpen(false), []);

  const completeSubmit = useCallback(async () => {
    if (!session || state.submitting) return;
    dispatch({ type: 'submit_start' });
    try {
      const answers = session.questions.map((question) => ({
        questionId: question.questionId,
        selectedIndex: state.answers[question.questionId] ?? null,
      }));
      const result = await api.submitAttempt(session.attemptId, answers);
      cacheResult(result);
      removeAttemptSession(session.attemptId);
      navigate(`/result/${result.attemptId}`, { replace: true, state: { result } });
    } catch (submitError) {
      dispatch({ type: 'submit_error', message: friendlyError(submitError) });
    }
  }, [navigate, session, state.answers, state.submitting]);

  const confirmLeave = useCallback(() => {
    setLeaveOpen(false);
    navigate('/');
  }, [navigate]);

  useEffect(() => {
    if (!session || !currentQuestion) return;
    const handleKey = (event: KeyboardEvent) => {
      if (event.defaultPrevented || event.ctrlKey || event.metaKey || event.altKey) return;
      if (submitOpen || leaveOpen || state.submitting) return;
      const target = event.target as HTMLElement | null;
      if (
        target &&
        (target.tagName === 'INPUT' ||
          target.tagName === 'TEXTAREA' ||
          target.tagName === 'SELECT' ||
          target.isContentEditable)
      ) {
        return;
      }
      if (event.key >= '1' && event.key <= '4') {
        const optionIndex = Number(event.key) - 1;
        if (optionIndex < currentQuestion.options.length) {
          event.preventDefault();
          dispatch({ type: 'select', questionId: currentQuestion.questionId, optionIndex });
        }
      } else if (event.key === 'ArrowLeft') {
        event.preventDefault();
        dispatch({ type: 'go', index: state.current - 1, total });
      } else if (event.key === 'ArrowRight') {
        event.preventDefault();
        dispatch({ type: 'go', index: state.current + 1, total });
      }
    };
    window.addEventListener('keydown', handleKey);
    return () => window.removeEventListener('keydown', handleKey);
  }, [session, currentQuestion, submitOpen, leaveOpen, state.submitting, state.current, total]);

  if (!session || !currentQuestion) {
    return (
      <div className="attempt-missing">
        <Logo asLink={false} />
        <EmptyState
          icon={<FileIcon size={24} />}
          title="This attempt is not open here"
          action={
            <div className="attempt-missing__actions">
              <Link className="btn btn--primary" to="/">
                Back to desk
              </Link>
              <Link className="btn btn--ghost" to="/history">
                View history
              </Link>
            </div>
          }
        >
          An attempt only lives in the tab where it was started. It may already be submitted, or this tab
          was closed. Open the quiz from the desk to start a fresh one.
        </EmptyState>
      </div>
    );
  }

  const selectedIndex = state.answers[currentQuestion.questionId] ?? null;
  const isLast = state.current === total - 1;
  const answeredCount = total - unansweredCount;
  const progressPct = total > 0 ? ((state.current + 1) / total) * 100 : 0;

  return (
    <div className="attempt">
      <header className="attempt-bar">
        <button type="button" className="btn btn--ghost btn--sm attempt-bar__leave" onClick={openLeave}>
          <ArrowLeftIcon size={16} /> Leave
        </button>
        <span className="attempt-bar__title" title={session.title}>
          {session.title}
        </span>
        <ElapsedClock startedAtMs={session.startedAtLocalMs} />
      </header>

      <main className="attempt-main">
        <div
          className="attempt-progress"
          role="progressbar"
          aria-label="Quiz position"
          aria-valuemin={1}
          aria-valuemax={total}
          aria-valuenow={state.current + 1}
        >
          <span style={{ width: `${progressPct}%` }} />
        </div>

        <div className="attempt-grid">
          <section className="attempt-question" aria-label="Question">
            <QuestionCard
              key={currentQuestion.questionId}
              question={currentQuestion}
              number={state.current + 1}
              total={total}
              selectedIndex={selectedIndex}
              disabled={state.submitting}
              onSelect={selectOption}
            />
            <div className="attempt-nav">
              <button
                type="button"
                className="btn btn--ghost"
                onClick={() => goTo(state.current - 1)}
                disabled={state.current === 0 || state.submitting}
              >
                <ArrowLeftIcon size={17} /> Previous
              </button>
              {isLast ? (
                <button type="button" className="btn btn--primary" onClick={openSubmit} disabled={state.submitting}>
                  Review &amp; submit <ArrowRightIcon size={17} />
                </button>
              ) : (
                <button
                  type="button"
                  className="btn btn--primary"
                  onClick={() => goTo(state.current + 1)}
                  disabled={state.submitting}
                >
                  Next question <ArrowRightIcon size={17} />
                </button>
              )}
            </div>
          </section>

          <AnswerSheet
            questions={session.questions}
            answers={state.answers}
            current={state.current}
            onJump={goTo}
            onSubmit={openSubmit}
            disabled={state.submitting}
          />
        </div>
      </main>

      <ConfirmDialog
        open={submitOpen}
        title="Submit this quiz?"
        confirmLabel="Submit quiz"
        cancelLabel="Keep working"
        busy={state.submitting}
        error={state.error}
        onConfirm={() => void completeSubmit()}
        onCancel={closeSubmit}
      >
        <p className="dialog__line">
          You answered <strong>{answeredCount} of {total}</strong> questions.
        </p>
        {unansweredCount > 0 ? (
          <p className="dialog__note dialog__note--warn">
            {unansweredCount} {unansweredCount === 1 ? 'question is' : 'questions are'} unanswered. They
            count as wrong.
          </p>
        ) : (
          <p className="dialog__note">Every question has an answer.</p>
        )}
        <p className="dialog__note">
          The timer on the server stops when you submit. You cannot change answers after that.
        </p>
      </ConfirmDialog>

      <ConfirmDialog
        open={leaveOpen}
        title="Leave this attempt?"
        confirmLabel="Leave quiz"
        cancelLabel="Stay here"
        tone="danger"
        onConfirm={confirmLeave}
        onCancel={closeLeave}
      >
        <p className="dialog__line">Your answers stay in this tab. The timer keeps running on the server.</p>
        <p className="dialog__note">
          Use your browser&apos;s Back button to return to this question. This attempt is not listed on the
          desk until you submit it.
        </p>
      </ConfirmDialog>
    </div>
  );
}
