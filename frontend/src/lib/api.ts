import type {
  AttemptResult,
  AttemptSummary,
  AuthResponse,
  CareerOptions,
  CareerProfileInput,
  CareerRecommendationResponse,
  ErrorEnvelope,
  FieldViolation,
  ModelInfo,
  QuizPublic,
  QuizSummary,
  StartAttemptResponse,
  SystemHealth,
  User,
} from './types';
import { getApiToken, notifyUnauthorized } from './storage';

export const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8080').replace(/\/+$/, '');

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly details: FieldViolation[];

  constructor(status: number, code: string, message: string, details: FieldViolation[] = []) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

const FRIENDLY_MESSAGES: Record<string, string> = {
  ai_service_unavailable: 'The AI service is offline. Start the Python AI service on port 8000, then try again.',
  ai_service_auth_error: 'The backend and AI service keys do not match. Use the same SERVICE_API_KEY for both.',
  ai_service_error: 'The AI service sent back something unexpected. Try again.',
  prediction_failed: 'The AI service could not grade this attempt. Your answers are safe. Try again.',
  model_not_loaded: 'The AI model is not loaded yet. Check the Python service, then try again.',
  career_model_not_loaded:
    'The career model is not loaded. Train it with step9_train_career_model.py, then restart the Python service.',
  career_prediction_failed: 'The career model could not score this profile. Try again.',
  unsupported_file_type: 'That file type is not supported. Use a PDF, DOCX, MD, or TXT file.',
  file_too_large: 'That file is too large. The limit is 10 MB.',
  username_taken: 'That username is already taken. Pick another one.',
  invalid_credentials: 'Wrong username or password. Try again.',
  unauthorized: 'Your session has ended. Log in again.',
  forbidden: 'You do not have access to that.',
  quiz_not_found: 'That quiz was not found.',
  attempt_not_found: 'That attempt was not found.',
  attempt_in_progress: 'That attempt has not been submitted yet.',
  attempt_already_submitted: 'This attempt was already submitted.',
  network_error: 'Cannot reach the backend at localhost:8080. Make sure it is running, then try again.',
  timeout: 'The request took too long. Try again.',
};

export function friendlyError(error: unknown): string {
  if (error instanceof ApiError) {
    if (error.code === 'validation_error' && error.details.length > 0) {
      const parts = error.details
        .filter((item) => item.field || item.message)
        .map((item) => {
          const field = item.field ? `${item.field}: ` : '';
          return `${field}${item.message ?? 'invalid value'}`;
        });
      if (parts.length > 0) return parts.join(' ');
    }
    const friendly = FRIENDLY_MESSAGES[error.code];
    if (friendly) return friendly;
    return error.message || 'Something went wrong. Try again.';
  }
  return 'Something went wrong. Try again.';
}

interface RequestOptions {
  method?: 'GET' | 'POST';
  body?: unknown;
  formData?: FormData;
  auth?: boolean;
  signal?: AbortSignal;
  timeoutMs?: number;
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const {
    method = 'GET',
    body,
    formData,
    auth = true,
    signal,
    timeoutMs = 20000,
  } = options;

  const headers: Record<string, string> = { Accept: 'application/json' };
  if (auth) {
    const token = getApiToken();
    if (token) headers.Authorization = `Bearer ${token}`;
  }

  let payload: BodyInit | undefined;
  if (formData) {
    payload = formData;
  } else if (body !== undefined) {
    headers['Content-Type'] = 'application/json';
    payload = JSON.stringify(body);
  }

  const controller = new AbortController();
  let timedOut = false;
  const onCallerAbort = () => controller.abort();
  if (signal) {
    if (signal.aborted) controller.abort();
    else signal.addEventListener('abort', onCallerAbort, { once: true });
  }
  const timer = window.setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);

  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, {
      method,
      headers,
      body: payload,
      signal: controller.signal,
    });
  } catch (error) {
    window.clearTimeout(timer);
    signal?.removeEventListener('abort', onCallerAbort);
    if (signal?.aborted) throw error;
    if (timedOut) throw new ApiError(0, 'timeout', 'The request took too long. Try again.');
    throw new ApiError(0, 'network_error', 'Cannot reach the backend.');
  }
  window.clearTimeout(timer);
  signal?.removeEventListener('abort', onCallerAbort);

  const text = await response.text();
  let data: unknown = null;
  if (text) {
    try {
      data = JSON.parse(text) as unknown;
    } catch {
      data = null;
    }
  }

  if (!response.ok) {
    const envelope = data as Partial<ErrorEnvelope> | null;
    const payloadError = envelope?.error;
    const error = new ApiError(
      response.status,
      payloadError?.code ?? 'http_error',
      payloadError?.message ?? (response.statusText || 'Request failed.'),
      payloadError?.details ?? [],
    );
    if (auth && response.status === 401) notifyUnauthorized();
    throw error;
  }

  return data as T;
}

export const api = {
  register(input: { username: string; password: string; displayName?: string }): Promise<AuthResponse> {
    return request<AuthResponse>('/api/auth/register', { method: 'POST', body: input, auth: false });
  },
  login(input: { username: string; password: string }): Promise<AuthResponse> {
    return request<AuthResponse>('/api/auth/login', { method: 'POST', body: input, auth: false });
  },
  me(): Promise<User> {
    return request<User>('/api/auth/me');
  },
  uploadQuiz(file: File, seed: number | null, signal?: AbortSignal): Promise<QuizPublic> {
    const formData = new FormData();
    formData.append('file', file);
    const query = seed !== null ? `?seed=${encodeURIComponent(String(seed))}` : '';
    return request<QuizPublic>(`/api/documents/quiz${query}`, {
      method: 'POST',
      formData,
      signal,
      timeoutMs: 130000,
    });
  },
  listQuizzes(signal?: AbortSignal): Promise<QuizSummary[]> {
    return request<QuizSummary[]>('/api/quizzes', { signal });
  },
  getQuiz(quizId: number, signal?: AbortSignal): Promise<QuizPublic> {
    return request<QuizPublic>(`/api/quizzes/${quizId}`, { signal });
  },
  startAttempt(quizId: number, signal?: AbortSignal): Promise<StartAttemptResponse> {
    return request<StartAttemptResponse>(`/api/quizzes/${quizId}/attempts`, { method: 'POST', signal });
  },
  submitAttempt(
    attemptId: number,
    answers: Array<{ questionId: string; selectedIndex: number | null }>,
    signal?: AbortSignal,
  ): Promise<AttemptResult> {
    return request<AttemptResult>(`/api/attempts/${attemptId}/submit`, {
      method: 'POST',
      body: { answers },
      signal,
      timeoutMs: 130000,
    });
  },
  getAttempt(attemptId: number, signal?: AbortSignal): Promise<AttemptResult> {
    return request<AttemptResult>(`/api/attempts/${attemptId}`, { signal });
  },
  listAttempts(quizId?: number, signal?: AbortSignal): Promise<AttemptSummary[]> {
    const query = quizId !== undefined ? `?quizId=${encodeURIComponent(String(quizId))}` : '';
    return request<AttemptSummary[]>(`/api/attempts${query}`, { signal });
  },
  systemHealth(signal?: AbortSignal): Promise<SystemHealth> {
    return request<SystemHealth>('/api/system/health', { auth: false, signal });
  },
  modelInfo(signal?: AbortSignal): Promise<ModelInfo> {
    return request<ModelInfo>('/api/system/model-info', { auth: false, signal });
  },
  careerOptions(signal?: AbortSignal): Promise<CareerOptions> {
    return request<CareerOptions>('/api/career/options', { signal });
  },
  recommendCareer(profile: CareerProfileInput, signal?: AbortSignal): Promise<CareerRecommendationResponse> {
    return request<CareerRecommendationResponse>('/api/career/recommend', {
      method: 'POST',
      body: profile,
      signal,
      timeoutMs: 60000,
    });
  },
};
