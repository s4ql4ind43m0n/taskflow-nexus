export type TaskStatus = "TODO" | "IN_PROGRESS" | "DONE";
export type TaskPriority = "LOW" | "MEDIUM" | "HIGH";
export type Role = "admin" | "member";

export type User = {
  id: number;
  name: string;
  email: string;
  role: Role;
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
  updated_at: string | null;
  completed_at: string | null;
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
  password: string;
  role: Role;
};

export type ProjectCreate = {
  title: string;
  description?: string | null;
  user_id?: number;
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

export type PageKey = "admin" | "my" | "users" | "projects" | "tasks";

export type Token = {
  access_token: string;
  token_type: string;
  expires_in: number;
};

// --- Reports (see app/schemas.py for the definitions) ---

export type OrgSummary = {
  as_of: string;
  users: number;
  projects: number;
  tasks: number;
  open_tasks: number;
  in_progress_tasks: number;
  done_tasks: number;
  overdue_tasks: number;
  completion_rate: number;
  median_cycle_time_days: number | null;
  completed_last_30_days: number;
};

export type PersonalSummary = Omit<OrgSummary, "users"> & {
  due_next_7_days: number;
};

export type WeeklyPoint = {
  week_start: string;
  created: number;
  completed: number;
};

export type TrendResponse = {
  as_of: string;
  weeks: number;
  points: WeeklyPoint[];
};

export type WorkloadRow = {
  user_id: number;
  name: string;
  email: string;
  role: Role;
  projects: number;
  open_tasks: number;
  overdue_tasks: number;
  done_last_30_days: number;
};

export type ProjectProgressRow = {
  project_id: number;
  title: string;
  owner_id: number;
  owner_name: string;
  total: number;
  todo: number;
  in_progress: number;
  done: number;
  overdue: number;
  progress: number;
};

export type CountByKey = { key: string; count: number };

export type Breakdown = {
  as_of: string;
  by_status: CountByKey[];
  by_priority: CountByKey[];
};

export type TaskListItem = {
  id: number;
  title: string;
  status: TaskStatus;
  priority: TaskPriority;
  due_date: string | null;
  project_id: number;
  project_title: string;
  owner_id: number;
  owner_name: string;
  days_overdue: number | null;
  days_until_due: number | null;
};

export type TaskListReport = {
  as_of: string;
  total: number;
  items: TaskListItem[];
};
