import { memo, useCallback, useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowRightIcon, FileIcon } from '../components/Icons';
import { DifficultyMixBar, DifficultyMixLegend } from '../components/Difficulty';
import { EmptyState, ErrorPanel, LineSkeleton } from '../components/Feedback';
import { UploadTray } from '../components/UploadTray';
import { useAuth } from '../context/AuthContext';
import { useSystemStatus } from '../context/SystemStatusContext';
import { useToast } from '../context/ToastContext';
import { useDocumentTitle } from '../hooks/useDocumentTitle';
import { api, friendlyError } from '../lib/api';
import { isAbortError } from '../lib/errors';
import { formatWhen } from '../lib/format';
import type { QuizPublic, QuizSummary } from '../lib/types';
import './DashboardPage.css';

const QuizRow = memo(function QuizRow({ quiz }: { quiz: QuizSummary }) {
  return (
    <Link to={`/quiz/${quiz.id}`} className="quiz-row">
      <span className="quiz-row__main">
        <span className="quiz-row__title">{quiz.title}</span>
        <span className="quiz-row__meta">
          {quiz.questionCount} questions, created {formatWhen(quiz.createdAt)}
        </span>
      </span>
      <span className="quiz-row__mix">
        <DifficultyMixBar mix={quiz.difficultyMix} className="mix-bar--row" />
        <DifficultyMixLegend mix={quiz.difficultyMix} />
      </span>
      <span className="quiz-row__go" aria-hidden="true">
        <ArrowRightIcon size={17} />
      </span>
    </Link>
  );
});

function QuizListSkeleton() {
  return (
    <div className="quiz-list-skeleton" aria-busy="true" aria-label="Loading your quizzes">
      {[0, 1, 2].map((row) => (
        <div className="quiz-list-skeleton__row" key={row}>
          <div className="quiz-list-skeleton__main">
            <LineSkeleton width={row === 1 ? '46%' : '58%'} height={18} />
            <LineSkeleton width="32%" height={12} />
          </div>
          <LineSkeleton width={160} height={10} />
        </div>
      ))}
    </div>
  );
}

function greetingWord(): string {
  const hour = new Date().getHours();
  if (hour < 12) return 'Good morning';
  if (hour < 18) return 'Good afternoon';
  return 'Good evening';
}

export default function DashboardPage() {
  useDocumentTitle('Desk — Quizbench');
  const { user } = useAuth();
  const { toast } = useToast();
  const navigate = useNavigate();
  const { status, model } = useSystemStatus();

  const [quizzes, setQuizzes] = useState<QuizSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    let cancelled = false;
    setLoading(true);
    setError(null);
    api
      .listQuizzes(controller.signal)
      .then((data) => {
        if (cancelled) return;
        setQuizzes(data);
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

  const handleUploaded = useCallback(
    (quiz: QuizPublic) => {
      toast('Quiz ready. Press start when you want to begin.', 'success');
      navigate(`/quiz/${quiz.id}`, { state: { fresh: true } });
    },
    [navigate, toast],
  );

  const greeting = greetingWord();
  const name = user?.displayName?.trim() || user?.username || 'there';
  const layers = model?.hidden_layers;
  const modelNote =
    layers && layers.length > 0
      ? `Scored by a neural net with ${layers.length} hidden layers (${layers.join(', ')}) and ${
          typeof model?.parameter_count === 'number' ? `${model.parameter_count.toLocaleString()} parameters.` : 'a few thousand weights.'
        }`
      : 'Scored by a small neural net trained on quiz attempts.';

  return (
    <div className="dashboard">
      <header className="page-head">
        <p className="greeting">
          {greeting}, {name}.
        </p>
        <h1>Turn your notes into a quiz.</h1>
        <p className="lede">
          Upload a PDF, DOCX, Markdown, or TXT file. We find the key sentences, build ten questions, and
          score your attempt on the server.
        </p>
      </header>

      {status === 'ai_offline' && (
        <div className="notice notice--warn" role="status">
          <strong>The AI service is offline.</strong> Start the Python service on port 8000 to upload
          documents and grade quizzes. Saved quizzes and results still work.
        </div>
      )}
      {status === 'backend_offline' && (
        <div className="notice notice--warn" role="status">
          <strong>The backend is offline.</strong> Start Spring Boot on port 8080, then reload this page.
        </div>
      )}

      <div className="desk-grid">
        <UploadTray onUploaded={handleUploaded} />
        <aside className="how-card" aria-labelledby="how-title">
          <h2 id="how-title">How it works</h2>
          <ol className="how-list">
            <li>
              <span className="how-list__num" aria-hidden="true">
                1
              </span>
              <div>
                <strong>Upload your notes</strong>
                <p>PDF, DOCX, Markdown, or TXT, up to 10 MB. The quiz comes from the most central sentences.</p>
              </div>
            </li>
            <li>
              <span className="how-list__num" aria-hidden="true">
                2
              </span>
              <div>
                <strong>Answer at your pace</strong>
                <p>One question at a time. Move back and forth and change answers. The timer runs on the server from the moment you start.</p>
              </div>
            </li>
            <li>
              <span className="how-list__num" aria-hidden="true">
                3
              </span>
              <div>
                <strong>Review the read</strong>
                <p>Get your score, the correct answers with source lines, and the class the neural net predicts.</p>
              </div>
            </li>
          </ol>
          <p className="how-card__note">{modelNote}</p>
          <Link
            to="/model"
            className="how-card__model-link group mt-3 inline-flex w-fit items-center gap-1.5 rounded-[5px] text-[12.5px] leading-[1.4] [font-weight:650] text-[#cfe0ff] no-underline hover:text-white hover:underline hover:underline-offset-3"
          >
            Open the full model report
            <ArrowRightIcon
              size={14}
              className="transition-transform duration-150 group-hover:translate-x-0.5"
            />
          </Link>
        </aside>
      </div>

      <section className="quizzes" aria-labelledby="quizzes-title">
        <div className="section-head">
          <h2 id="quizzes-title">Your quizzes</h2>
          {!loading && !error && quizzes.length > 0 && (
            <Link to="/history" className="text-link">
              View attempt history
            </Link>
          )}
        </div>

        {loading && <QuizListSkeleton />}

        {!loading && error && (
          <ErrorPanel
            title="Your quizzes did not load"
            message={error}
            onRetry={() => setReloadKey((key) => key + 1)}
          />
        )}

        {!loading && !error && quizzes.length === 0 && (
          <EmptyState
            icon={<FileIcon size={24} />}
            title="No quizzes yet"
            action={
              <a className="btn btn--primary" href="#upload">
                Choose your first file
              </a>
            }
          >
            Upload a study document above. Your quizzes will collect here so you can retake them any time.
          </EmptyState>
        )}

        {!loading && !error && quizzes.length > 0 && (
          <div className="quiz-list">
            {quizzes.map((quiz) => (
              <QuizRow key={quiz.id} quiz={quiz} />
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
