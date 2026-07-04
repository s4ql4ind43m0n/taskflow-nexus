export type TaskStatus = "TODO" | "IN_PROGRESS" | "DONE";
export type TaskPriority = "LOW" | "MEDIUM" | "HIGH";

export type User = {
  id: number;
  name: string;
  email: string;
  created_at: string | null;
};

export type Project = {
  id: number;
  title: string;
  description: string | null;
  user_id: number;
  created_at: string | null;
};

export type Task = {
  id: number;
  title: string;
  description: string | null;
  status: TaskStatus;
  priority: TaskPriority;
  due_date: string | null;
  is_deleted: boolean;
  project_id: number;
  created_at: string | null;
};

export type PaginatedResponse<T> = {
  items: T[];
  total: number;
  skip: number;
  limit: number;
};

export type UserCreate = {
  name: string;
  email: string;
};

export type ProjectCreate = {
  title: string;
  description?: string | null;
  user_id: number;
};

export type TaskCreate = {
  title: string;
  description?: string | null;
  due_date?: string | null;
  status?: TaskStatus;
  priority?: TaskPriority;
  project_id: number;
};

export type ToastKind = "success" | "error" | "info";

export type ToastMessage = {
  id: number;
  kind: ToastKind;
  title: string;
  message?: string;
};

export type Notify = Omit<ToastMessage, "id">;

export type PageKey = "dashboard" | "users" | "projects" | "tasks";
