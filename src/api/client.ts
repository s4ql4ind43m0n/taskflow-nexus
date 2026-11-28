import axios, { AxiosError } from "axios";

import type {
  Breakdown,
  OrgSummary,
  PaginatedResponse,
  PersonalSummary,
  Project,
  ProjectCreate,
  ProjectProgressRow,
  Task,
  TaskCreate,
  TaskListReport,
  TaskPriority,
  TaskStatus,
  Token,
  TrendResponse,
  User,
  UserCreate,
  WorkloadRow,
} from "../types";

export const API_BASE_URL: string =
  import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000";

const TOKEN_KEY = "taskflow.token";

// The access token lives in memory and in localStorage so a reload keeps the
// session until the token expires (see the README's security notes).
let accessToken: string | null = readStoredToken();

function readStoredToken(): string | null {
  try {
    return window.localStorage.getItem(TOKEN_KEY);
  } catch {
    return null;
  }
}

export function getToken(): string | null {
  return accessToken;
}

export function setToken(token: string | null) {
  accessToken = token;
  try {
    if (token) {
      window.localStorage.setItem(TOKEN_KEY, token);
    } else {
      window.localStorage.removeItem(TOKEN_KEY);
    }
  } catch {
    // Storage can be unavailable (private mode); the in-memory token still works.
  }
}

type UnauthorizedListener = () => void;
const unauthorizedListeners = new Set<UnauthorizedListener>();

/** Called whenever the API answers 401 to an authenticated request. */
export function onUnauthorized(listener: UnauthorizedListener): () => void {
  unauthorizedListeners.add(listener);
  return () => unauthorizedListeners.delete(listener);
}

export const client = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    "Content-Type": "application/json",
  },
});

client.interceptors.request.use((config) => {
  if (accessToken) {
    config.headers.Authorization = `Bearer ${accessToken}`;
  }
  return config;
});

client.interceptors.response.use(
  (response) => response,
  (error: unknown) => {
    if (
      axios.isAxiosError(error) &&
      error.response?.status === 401 &&
      !error.config?.url?.startsWith("/auth/login")
    ) {
      setToken(null);
      unauthorizedListeners.forEach((listener) => listener());
    }
    return Promise.reject(error);
  },
);

type ListParams = {
  skip?: number;
  limit?: number;
};

type ProjectListParams = ListParams & {
  user_id?: number;
};

type TaskListParams = ListParams & {
  status?: TaskStatus;
  priority?: TaskPriority;
  project_id?: number;
};

type ReportParams = {
  as_of?: string;
  weeks?: number;
  limit?: number;
  days?: number;
};

const get = <T,>(url: string, params?: object) =>
  client.get<T>(url, { params }).then((response) => response.data);

export const api = {
  login: (email: string, password: string) =>
    client
      .post<Token>(
        "/auth/login",
        new URLSearchParams({ username: email, password }),
        { headers: { "Content-Type": "application/x-www-form-urlencoded" } },
      )
      .then((response) => response.data),
  me: () => get<User>("/auth/me"),

  getUsers: (params: ListParams = {}) =>
    get<PaginatedResponse<User>>("/users", params),
  createUser: (payload: UserCreate) =>
    client.post<User>("/users", payload).then((response) => response.data),
  deleteUser: (userId: number) => client.delete<void>(`/users/${userId}`),

  getProjects: (params: ProjectListParams = {}) =>
    get<PaginatedResponse<Project>>("/projects", params),
  createProject: (payload: ProjectCreate) =>
    client
      .post<Project>("/projects", payload)
      .then((response) => response.data),
  deleteProject: (projectId: number) =>
    client.delete<void>(`/projects/${projectId}`),

  getTasks: (params: TaskListParams = {}) =>
    get<PaginatedResponse<Task>>("/tasks", params),
  createTask: (payload: TaskCreate) =>
    client.post<Task>("/tasks", payload).then((response) => response.data),
  updateTaskStatus: (taskId: number, status: TaskStatus) =>
    client
      .patch<Task>(`/tasks/${taskId}/status`, { status })
      .then((response) => response.data),
  updateTaskPriority: (taskId: number, priority: TaskPriority) =>
    client
      .patch<Task>(`/tasks/${taskId}/priority`, { priority })
      .then((response) => response.data),
  deleteTask: (taskId: number) => client.delete<void>(`/tasks/${taskId}`),

  reports: {
    adminSummary: (params: ReportParams = {}) =>
      get<OrgSummary>("/reports/admin/summary", params),
    adminTrend: (params: ReportParams = {}) =>
      get<TrendResponse>("/reports/admin/trend", params),
    adminWorkload: (params: ReportParams = {}) =>
      get<WorkloadRow[]>("/reports/admin/workload", params),
    adminProjects: (params: ReportParams = {}) =>
      get<ProjectProgressRow[]>("/reports/admin/projects", params),
    adminStatus: (params: ReportParams = {}) =>
      get<Breakdown>("/reports/admin/status-distribution", params),
    adminOverdue: (params: ReportParams = {}) =>
      get<TaskListReport>("/reports/admin/overdue", params),

    mySummary: (params: ReportParams = {}) =>
      get<PersonalSummary>("/reports/me/summary", params),
    myBreakdown: (params: ReportParams = {}) =>
      get<Breakdown>("/reports/me/breakdown", params),
    myTrend: (params: ReportParams = {}) =>
      get<TrendResponse>("/reports/me/trend", params),
    myUpcoming: (params: ReportParams = {}) =>
      get<TaskListReport>("/reports/me/upcoming", params),
    myOverdue: (params: ReportParams = {}) =>
      get<TaskListReport>("/reports/me/overdue", params),
  },
};

export function getApiErrorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const axiosError = error as AxiosError<{ detail?: unknown }>;
    const detail = axiosError.response?.data?.detail;
    if (typeof detail === "string") {
      return detail;
    }
    if (Array.isArray(detail) && detail.length > 0) {
      // FastAPI validation errors: [{loc, msg, ...}]
      return detail
        .map((item: { msg?: string }) => item.msg ?? "Invalid value")
        .join("; ");
    }
    return axiosError.message ?? "The API request failed.";
  }

  if (error instanceof Error) {
    return error.message;
  }

  return "Something went wrong.";
}
