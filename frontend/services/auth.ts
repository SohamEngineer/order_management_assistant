/** All authentication requests. Components never call the API directly. */
import { isAxiosError } from "axios";

import { api, API_PREFIX, refreshSession, type Session } from "@/lib/api";

export type FieldErrors = Partial<Record<string, string>>;

export class AuthError extends Error {
  constructor(
    message: string,
    readonly fieldErrors: FieldErrors = {},
  ) {
    super(message);
    this.name = "AuthError";
  }
}

export type User = {
  id: number;
  full_name: string;
  email: string;
  phone: string | null;
  role: "CUSTOMER" | "ADMIN";
};

export type Credentials = { email: string; password: string; remember: boolean };
export type NewAccount = { name: string; email: string; password: string };
export type Profile = { full_name: string; phone: string };
export type PasswordChange = { current_password: string; new_password: string };

type ErrorBody = {
  error?: { code: string; message: string; details?: { field: string; message: string }[] };
};

/** The API calls it `full_name`; the signup form calls it `name`. */
const FORM_FIELDS: Record<string, string> = { full_name: "name" };

/** Turns a failed request into a message the forms can show. */
export function toAuthError(error: unknown, formFields = FORM_FIELDS): AuthError {
  if (!isAxiosError<ErrorBody>(error) || !error.response?.data?.error) {
    return new AuthError("The server could not be reached. Please try again.");
  }
  const { code, message, details = [] } = error.response.data.error;
  const fields: FieldErrors = {};
  for (const detail of details) fields[formFields[detail.field] ?? detail.field] = detail.message;
  if (code === "email_already_registered") fields.email = "Already in use.";
  return new AuthError(message, fields);
}

/** Runs a request. A failure becomes an `AuthError`, which every form can show. */
export async function send<T>(
  request: () => Promise<{ data: T }>,
  formFields?: Record<string, string>,
) {
  try {
    return (await request()).data;
  } catch (error) {
    throw toAuthError(error, formFields);
  }
}

export async function signup({ name, email, password }: NewAccount): Promise<void> {
  await send(() => api.post(`${API_PREFIX}/auth/register`, { full_name: name, email, password }));
}

export async function requestToken({ email, password, remember }: Credentials) {
  return send(() =>
    api.post<Session<User>>(`${API_PREFIX}/auth/login`, { email, password, remember }),
  );
}

/** Signs back in with the refresh cookie, for example after a reload. */
export async function restoreSession(): Promise<User | null> {
  try {
    return (await refreshSession<User>()).user;
  } catch {
    return null;
  }
}

export async function requestLogout(): Promise<void> {
  await send(() => api.post(`${API_PREFIX}/auth/logout`));
}

export async function updateProfile(profile: Profile): Promise<User> {
  return send(() => api.patch<User>(`${API_PREFIX}/auth/me`, profile), {});
}

export async function changePassword(change: PasswordChange): Promise<void> {
  await send(() => api.post(`${API_PREFIX}/auth/change-password`, change), {});
}
