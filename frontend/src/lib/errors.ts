export function getErrorMessage(error: unknown): string {
  if (error instanceof Error) {
    return error.message || 'Something went wrong.';
  }
  return 'Something went wrong.';
}

export function isAbortError(error: unknown): boolean {
  return (
    (error instanceof DOMException && error.name === 'AbortError') ||
    (error instanceof Error && error.name === 'AbortError')
  );
}
