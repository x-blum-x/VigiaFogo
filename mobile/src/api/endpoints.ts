import { api } from './client';
import type {
  AdminPlan,
  Camera,
  CameraType,
  Collaborator,
  Farm,
  Invitation,
  Plan,
  Subscription,
  TokenPair,
  Usage,
  User,
} from './types';

export const authApi = {
  register: (body: { email: string; name: string; password: string; plan_code: string }) =>
    api<User>('/auth/register', { method: 'POST', body, auth: false }),
  login: (email: string, password: string) =>
    api<TokenPair>('/auth/login', { method: 'POST', body: { email, password }, auth: false }),
  logout: (refresh_token: string) =>
    api<void>('/auth/logout', { method: 'POST', body: { refresh_token }, auth: false }),
  me: () => api<User>('/users/me'),
  subscription: () => api<Subscription>('/users/me/subscription'),
  usage: () => api<Usage>('/users/me/usage'),
};

export const plansApi = {
  list: () => api<Plan[]>('/plans', { auth: false }),
};

export type PlanInput = Partial<
  Omit<AdminPlan, 'id' | 'price' | 'limits' | 'created_at' | 'updated_at' | 'is_active'> & {
    max_farms: number | null;
    max_cameras: number | null;
    max_collaborators: number | null;
  }
>;

export const adminPlansApi = {
  list: () => api<AdminPlan[]>('/admin/plans'),
  get: (id: string) => api<AdminPlan>(`/admin/plans/${id}`),
  create: (body: PlanInput & { code: string }) => api<AdminPlan>('/admin/plans', { method: 'POST', body }),
  update: (id: string, body: PlanInput) => api<AdminPlan>(`/admin/plans/${id}`, { method: 'PATCH', body }),
  archive: (id: string) => api<AdminPlan>(`/admin/plans/${id}/archive`, { method: 'POST' }),
  restore: (id: string) => api<AdminPlan>(`/admin/plans/${id}/restore`, { method: 'POST' }),
};

export const farmsApi = {
  list: () => api<Farm[]>('/farms'),
  get: (id: string) => api<Farm>(`/farms/${id}`),
  create: (body: { name: string; latitude: number; longitude: number; description?: string }) =>
    api<Farm>('/farms', { method: 'POST', body }),
  update: (id: string, body: Partial<{ name: string; latitude: number; longitude: number; description: string }>) =>
    api<Farm>(`/farms/${id}`, { method: 'PATCH', body }),
  remove: (id: string) => api<void>(`/farms/${id}`, { method: 'DELETE' }),
};

export interface CameraInput {
  name: string;
  camera_type: CameraType;
  stream_url: string;
  heading_degrees?: number | null;
  field_of_view_degrees?: number | null;
  latitude?: number | null;
  longitude?: number | null;
  credentials?: { username: string; password: string } | null;
}

export const camerasApi = {
  list: (farmId: string) => api<Camera[]>(`/farms/${farmId}/cameras`),
  get: (id: string) => api<Camera>(`/cameras/${id}`),
  create: (farmId: string, body: CameraInput) =>
    api<Camera>(`/farms/${farmId}/cameras`, { method: 'POST', body }),
  update: (id: string, body: Partial<CameraInput> & { status?: 'active' | 'inactive' }) =>
    api<Camera>(`/cameras/${id}`, { method: 'PATCH', body }),
  remove: (id: string) => api<void>(`/cameras/${id}`, { method: 'DELETE' }),
};

export const collaboratorsApi = {
  list: () => api<Collaborator[]>('/collaborators'),
  invitations: () => api<Invitation[]>('/collaborators/invitations'),
  invite: (body: { email: string; farm_ids?: string[]; camera_ids?: string[] }) =>
    api<Invitation>('/collaborators/invitations', { method: 'POST', body }),
  revokeInvitation: (id: string) => api<void>(`/collaborators/invitations/${id}`, { method: 'DELETE' }),
  remove: (userId: string) => api<void>(`/collaborators/${userId}`, { method: 'DELETE' }),
  accept: (token: string) =>
    api<{ owner_id: string; since: string }>('/invitations/accept', { method: 'POST', body: { token } }),
};
