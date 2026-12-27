import type { PublicQuestion } from './types';

const PREFIX = 'quizbench.attempt.v1.';

export interface AttemptSession {
  attemptId: number;
  quizId: number;
  title: string;
  questions: PublicQuestion[];
  startedAtLocalMs: number;
  startedAtServer: string;
  answers: Record<string, number>;
  current: number;
}

export function loadAttemptSession(attemptId: number): AttemptSession | null {
  try {
    const raw = sessionStorage.getItem(PREFIX + attemptId);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<AttemptSession>;
    if (
      parsed.attemptId !== attemptId ||
      !Array.isArray(parsed.questions) ||
      parsed.questions.length === 0 ||
      typeof parsed.title !== 'string' ||
      typeof parsed.startedAtLocalMs !== 'number' ||
      typeof parsed.startedAtServer !== 'string' ||
      typeof parsed.quizId !== 'number'
    ) {
      return null;
    }
    const answers: Record<string, number> = {};
    if (parsed.answers && typeof parsed.answers === 'object') {
      for (const [key, value] of Object.entries(parsed.answers)) {
        if (typeof value === 'number' && Number.isInteger(value)) answers[key] = value;
      }
    }
    const current =
      typeof parsed.current === 'number' &&
      Number.isInteger(parsed.current) &&
      parsed.current >= 0 &&
      parsed.current < parsed.questions.length
        ? parsed.current
        : 0;
    return {
      attemptId: parsed.attemptId,
      quizId: parsed.quizId,
      title: parsed.title,
      questions: parsed.questions as PublicQuestion[],
      startedAtLocalMs: parsed.startedAtLocalMs,
      startedAtServer: parsed.startedAtServer,
      answers,
      current,
    };
  } catch {
    return null;
  }
}

export function saveAttemptSession(session: AttemptSession): void {
  try {
    sessionStorage.setItem(PREFIX + session.attemptId, JSON.stringify(session));
  } catch {
    // Session storage can be unavailable; the active page still keeps state in memory.
  }
}

export function removeAttemptSession(attemptId: number): void {
  try {
    sessionStorage.removeItem(PREFIX + attemptId);
  } catch {
    // Ignore blocked storage.
  }
}
