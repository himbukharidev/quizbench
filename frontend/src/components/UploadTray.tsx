import {
  useCallback,
  useEffect,
  useId,
  useRef,
  useState,
  type ChangeEvent,
  type DragEvent,
} from 'react';
import { api, friendlyError } from '../lib/api';
import type { QuizPublic } from '../lib/types';
import { Spinner } from './Feedback';
import { UploadIcon } from './Icons';
import './UploadTray.css';

const ACCEPTED = '.pdf,.docx,.md,.markdown,.txt';
const EXT_RE = /\.(pdf|docx|md|markdown|txt)$/i;
const MAX_BYTES = 10 * 1024 * 1024;
const STATUS_MESSAGES = [
  'Reading your notes…',
  'Finding the key topics…',
  'Writing the questions…',
  'Checking the answer key…',
];

function validateFile(file: File): string | null {
  if (file.size === 0) return 'That file is empty. Pick another file.';
  if (file.size > MAX_BYTES) return 'That file is too large. The limit is 10 MB.';
  if (!EXT_RE.test(file.name)) {
    return 'That file type is not supported. Use a PDF, DOCX, MD, or TXT file.';
  }
  return null;
}

function parseSeed(seedText: string): { value: number | null; error: string | null } {
  const trimmed = seedText.trim();
  if (trimmed === '') return { value: null, error: null };
  if (!/^\d+$/.test(trimmed)) return { value: null, error: 'Seed must be a whole number, 0 or more.' };
  const value = Number(trimmed);
  if (!Number.isSafeInteger(value) || value > 2147483647) {
    return { value: null, error: 'Seed is too large. Use a smaller number.' };
  }
  return { value, error: null };
}

function UploadingProgress({ fileName, onCancel }: { fileName: string; onCancel: () => void }) {
  const [index, setIndex] = useState(0);

  useEffect(() => {
    const timer = window.setInterval(() => {
      setIndex((value) => (value + 1) % STATUS_MESSAGES.length);
    }, 1800);
    return () => window.clearInterval(timer);
  }, []);

  return (
    <div className="tray-zone tray-zone--busy" role="status" aria-live="polite">
      <span className="tray-zone__icon tray-zone__icon--busy">
        <Spinner />
      </span>
      <span className="tray-zone__title tray-zone__title--sm">{STATUS_MESSAGES[index]}</span>
      <span className="tray-zone__file">{fileName}</span>
      <span className="tray-progress" aria-hidden="true">
        <span />
      </span>
      <button type="button" className="btn btn--ghost btn--sm" onClick={onCancel}>
        Cancel upload
      </button>
    </div>
  );
}

interface UploadTrayProps {
  onUploaded: (quiz: QuizPublic) => void;
}

export function UploadTray({ onUploaded }: UploadTrayProps) {
  const [phase, setPhase] = useState<'idle' | 'uploading'>('idle');
  const [activeFile, setActiveFile] = useState<File | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const [seedText, setSeedText] = useState('');

  const inputRef = useRef<HTMLInputElement>(null);
  const dragDepth = useRef(0);
  const abortRef = useRef<AbortController | null>(null);
  const seedId = useId();
  const seedHelpId = useId();

  useEffect(() => {
    return () => abortRef.current?.abort();
  }, []);

  const startUpload = useCallback(
    async (file: File) => {
      const localProblem = validateFile(file);
      if (localProblem) {
        setError(localProblem);
        return;
      }
      const seed = parseSeed(seedText);
      if (seed.error) {
        setError(seed.error);
        return;
      }

      const controller = new AbortController();
      abortRef.current = controller;
      setError(null);
      setActiveFile(file);
      setPhase('uploading');

      try {
        const quiz = await api.uploadQuiz(file, seed.value, controller.signal);
        if (controller.signal.aborted) return;
        abortRef.current = null;
        onUploaded(quiz);
      } catch (uploadError) {
        abortRef.current = null;
        if (controller.signal.aborted) {
          setPhase('idle');
          setActiveFile(null);
          return;
        }
        setPhase('idle');
        setActiveFile(null);
        setError(friendlyError(uploadError));
      }
    },
    [onUploaded, seedText],
  );

  const handleFileInput = (event: ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0] ?? null;
    event.target.value = '';
    if (file) void startUpload(file);
  };

  const handleCancel = () => {
    abortRef.current?.abort();
    abortRef.current = null;
    setPhase('idle');
    setActiveFile(null);
    setError(null);
  };

  const resetDrag = () => {
    dragDepth.current = 0;
    setDragging(false);
  };

  const handleDragEnter = (event: DragEvent<HTMLButtonElement>) => {
    event.preventDefault();
    dragDepth.current += 1;
    setDragging(true);
  };

  const handleDragOver = (event: DragEvent<HTMLButtonElement>) => {
    event.preventDefault();
    event.dataTransfer.dropEffect = 'copy';
  };

  const handleDragLeave = (event: DragEvent<HTMLButtonElement>) => {
    event.preventDefault();
    dragDepth.current = Math.max(0, dragDepth.current - 1);
    if (dragDepth.current === 0) setDragging(false);
  };

  const handleDrop = (event: DragEvent<HTMLButtonElement>) => {
    event.preventDefault();
    resetDrag();
    const file = event.dataTransfer.files?.[0];
    if (file) void startUpload(file);
  };

  return (
    <div className="tray-card" id="upload" tabIndex={-1}>
      <input
        ref={inputRef}
        type="file"
        accept={ACCEPTED}
        className="sr-only"
        tabIndex={-1}
        aria-hidden="true"
        onChange={handleFileInput}
      />

      {phase === 'uploading' && activeFile ? (
        <UploadingProgress fileName={activeFile.name} onCancel={handleCancel} />
      ) : (
        <button
          type="button"
          className={`tray-zone${dragging ? ' is-dragging' : ''}`}
          onClick={() => inputRef.current?.click()}
          onDragEnter={handleDragEnter}
          onDragOver={handleDragOver}
          onDragLeave={handleDragLeave}
          onDrop={handleDrop}
        >
          <span className="tray-zone__icon">
            <UploadIcon size={30} />
          </span>
          <span className="tray-zone__title">{dragging ? 'Drop it right here' : 'Drop your notes here'}</span>
          <span className="tray-zone__sub">or choose a file from your computer</span>
          <span className="tray-zone__hint">PDF, DOCX, Markdown, or TXT. Up to 10 MB.</span>
        </button>
      )}

      {error && (
        <p className="form-alert tray-card__error" role="alert">
          {error}
        </p>
      )}

      <div className="tray-foot">
        <details className="seed-options">
          <summary>Upload options</summary>
          <div className="seed-options__body">
            <label htmlFor={seedId}>Variation seed</label>
            <input
              id={seedId}
              className="input input--sm"
              inputMode="numeric"
              autoComplete="off"
              placeholder="Default"
              value={seedText}
              onChange={(event) => setSeedText(event.target.value)}
              disabled={phase === 'uploading'}
              aria-describedby={seedHelpId}
            />
            <span id={seedHelpId} className="seed-options__hint">
              Same seed gives the same quiz. A new seed shuffles options and answers.
            </span>
          </div>
        </details>
        <span className="tray-foot__note">10 questions per quiz</span>
      </div>
    </div>
  );
}
