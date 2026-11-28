import axios, { AxiosError } from "axios";

import type {
  PaginatedResponse,
  Project,
  ProjectCreate,
  Task,
  TaskCreate,
  TaskPriority,
  TaskStatus,
  User,
  UserCreate,
} from "../types";

export const API_BASE_URL: string =
  import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000";

export const client = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    "Content-Type": "application/json",
  },
});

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

export const api = {
  getUsers: (params: ListParams = {}) =>
    client
      .get<PaginatedResponse<User>>("/users", { params })
      .then((response) => response.data),
  createUser: (payload: UserCreate) =>
    client.post<User>("/users", payload).then((response) => response.data),
  deleteUser: (userId: number) => client.delete<void>(`/users/${userId}`),

  getProjects: (params: ProjectListParams = {}) =>
    client
      .get<PaginatedResponse<Project>>("/projects", { params })
      .then((response) => response.data),
  createProject: (payload: ProjectCreate) =>
    client
      .post<Project>("/projects", payload)
      .then((response) => response.data),
  deleteProject: (projectId: number) =>
    client.delete<void>(`/projects/${projectId}`),

  getTasks: (params: TaskListParams = {}) =>
    client
      .get<PaginatedResponse<Task>>("/tasks", { params })
      .then((response) => response.data),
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
};

export function getApiErrorMessage(error: unknown): string {
  if (axios.isAxiosError(error)) {
    const axiosError = error as AxiosError<{ detail?: string }>;
    return (
      axiosError.response?.data?.detail ??
      axiosError.message ??
      "The API request failed."
    );
  }

  if (error instanceof Error) {
    return error.message;
  }

  return "Something went wrong.";
}
