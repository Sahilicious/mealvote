import axios, { AxiosError, InternalAxiosRequestConfig } from 'axios';
import { authTokens } from './authTokens';

const baseURL = import.meta.env.VITE_API_BASE_URL ?? (import.meta.env.DEV ? 'http://localhost:8000/api/v1' : '');
if (!baseURL) throw new Error('VITE_API_BASE_URL must be configured for production.');

export const api = axios.create({
  baseURL: baseURL.replace(/\/$/, ''),
  headers: { 'Content-Type': 'application/json' },
  timeout: 15_000,
});

type RetryConfig = InternalAxiosRequestConfig & { _mealVoteRetried?: boolean };
let refreshRequest: Promise<string | null> | null = null;

function expireSession() {
  authTokens.clear();
  window.dispatchEvent(new Event('mealvote:session-expired'));
}

api.interceptors.request.use((config) => {
  const access = authTokens.getAccess();
  if (access) config.headers.Authorization = `Bearer ${access}`;
  return config;
});

api.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const request = error.config as RetryConfig | undefined;
    const url = request?.url ?? '';
    const authEndpoint = /\/auth\/(login|register|token\/refresh|logout)\//.test(url);
    if (error.response?.status !== 401 || !request || request._mealVoteRetried || authEndpoint) {
      return Promise.reject(error);
    }

    const refresh = authTokens.getRefresh();
    if (!refresh) {
      expireSession();
      return Promise.reject(error);
    }

    request._mealVoteRetried = true;
    if (!refreshRequest) {
      refreshRequest = axios
        .post<{ access: string; refresh?: string }>(`${baseURL.replace(/\/$/, '')}/auth/token/refresh/`, { refresh })
        .then(({ data }) => {
          authTokens.set(data.access, data.refresh ?? refresh);
          return data.access;
        })
        .catch(() => {
          expireSession();
          return null;
        })
        .finally(() => {
          refreshRequest = null;
        });
    }

    const newAccess = await refreshRequest;
    if (!newAccess) return Promise.reject(error);
    request.headers.Authorization = `Bearer ${newAccess}`;
    return api(request);
  },
);
