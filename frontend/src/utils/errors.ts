import axios from 'axios';

export function getErrorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const data = error.response?.data as Record<string, unknown> | undefined;
    if (typeof data?.detail === 'string') return data.detail;
    if (data) {
      const messages = Object.entries(data).flatMap(([field, value]) => {
        const entries = Array.isArray(value) ? value : [value];
        return entries.filter((item): item is string => typeof item === 'string')
          .map((message) => `${field === 'non_field_errors' ? '' : `${field.replace(/_/g, ' ')}: `}${message}`);
      });
      if (messages.length) return messages.join(' ');
    }
    if (error.code === 'ERR_NETWORK') return 'Could not reach the MealVote API. Check that Django is running and VITE_API_BASE_URL is correct.';
    return error.message || 'The request could not be completed.';
  }
  return error instanceof Error ? error.message : 'Something went wrong. Please try again.';
}

export function isNotFound(error: unknown) {
  return axios.isAxiosError(error) && error.response?.status === 404;
}
