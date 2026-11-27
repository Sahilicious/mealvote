import axios from 'axios';

/** Shared API client. Add request/response interceptors here as auth is introduced. */
export const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000/api/v1',
  headers: { 'Content-Type': 'application/json' },
  timeout: 10_000,
});
