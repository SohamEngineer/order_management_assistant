/**
 * The access token is kept in memory only, so it is gone after a reload. The refresh
 * token is in an HttpOnly cookie that scripts cannot read, and it gets a new one.
 */
let accessToken: string | null = null;

export const getToken = () => accessToken;

export function setToken(token: string) {
  accessToken = token;
}

export function clearToken() {
  accessToken = null;
}
