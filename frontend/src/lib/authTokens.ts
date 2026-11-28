const ACCESS_KEY = 'mealvote.access';
const REFRESH_KEY = 'mealvote.refresh';

export const authTokens = {
  getAccess: () => sessionStorage.getItem(ACCESS_KEY),
  getRefresh: () => sessionStorage.getItem(REFRESH_KEY),
  set(access: string, refresh: string) {
    sessionStorage.setItem(ACCESS_KEY, access);
    sessionStorage.setItem(REFRESH_KEY, refresh);
  },
  clear() {
    sessionStorage.removeItem(ACCESS_KEY);
    sessionStorage.removeItem(REFRESH_KEY);
  },
};

// Remove tokens written by older builds to persistent local storage.
try {
  localStorage.removeItem(ACCESS_KEY);
  localStorage.removeItem(REFRESH_KEY);
} catch {
  // Storage may be unavailable in privacy-restricted browser contexts.
}
