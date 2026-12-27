import type { AttemptResult, User } from './types';

const AUTH_KEY = 'quizbench.auth.v1';

export interface StoredAuth {
  token: string;
  user: User;
}

let memoryToken: string | null = null;
let unauthorizedHandler: (() => void) | null = null;

export function setApiToken(token: string | null): void {
  memoryToken = token;
}

export function getApiToken(): string | null {
  return memoryToken;
}

export function setUnauthorizedHandler(handler: (() => void) | null): void {
  unauthorizedHandler = handler;
}

export function notifyUnauthorized(): void {
  unauthorizedHandler?.();
}

export function loadAuth(): StoredAuth | null {
  try {
    const raw = localStorage.getItem(AUTH_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<StoredAuth>;
    if (typeof parsed.token !== 'string' || !parsed.user || typeof parsed.user.id !== 'number') {
      return null;
    }
    return { token: parsed.token, user: parsed.user as User };
  } catch {
    return null;
  }
}

export function saveAuth(auth: StoredAuth): void {
  try {
    localStorage.setItem(AUTH_KEY, JSON.stringify(auth));
  } catch {
    // Storage can be full or disabled; the session still works in memory.
  }
}

export function clearStoredAuth(): void {
  try {
    localStorage.removeItem(AUTH_KEY);
  } catch {
    // Ignore blocked storage.
  }
}

export const resultCache = new Map<number, AttemptResult>();

export function cacheResult(result: AttemptResult): void {
  resultCache.delete(result.attemptId);
  resultCache.set(result.attemptId, result);
  if (resultCache.size > 12) {
    const oldest = resultCache.keys().next().value;
    if (oldest !== undefined) resultCache.delete(oldest);
  }
}
