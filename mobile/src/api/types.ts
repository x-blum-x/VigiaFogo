/** Tipos espelhando as respostas da API (ver docs/api.md). */

export type AccessLevel = 'owner' | 'full' | 'partial';

export interface User {
  id: string;
  email: string;
  name: string;
  status: string;
  is_admin: boolean;
  created_at: string;
}

export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: 'bearer';
  expires_in: number;
}

export interface PlanLimits {
  max_farms: number | null;
  max_cameras: number | null;
  max_collaborators: number | null;
}

export interface Plan {
  id: string;
  code: string;
  name: string;
  description: string;
  icon: string | null;
  price_cents: number;
  price: string;
  currency: string;
  billing_period: 'monthly' | 'yearly';
  trial_days: number;
  limits: PlanLimits;
  features: string[];
  is_highlighted: boolean;
  contact_only: boolean;
  sort_order: number;
}

export interface AdminPlan extends Plan {
  is_public: boolean;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface Subscription {
  id: string;
  status: 'trialing' | 'active' | 'canceled';
  price_cents: number;
  currency: string;
  started_at: string;
  trial_ends_at: string | null;
  plan: Plan;
}

export interface UsageItem {
  used: number;
  limit: number | null;
}

export interface Usage {
  plan_code: string;
  farms: UsageItem;
  cameras: UsageItem;
  collaborators: UsageItem;
}

export interface Farm {
  id: string;
  name: string;
  description: string;
  latitude: number;
  longitude: number;
  camera_count: number;
  access: AccessLevel;
  created_at: string;
  updated_at: string;
}

export type CameraType = 'fixed' | 'ptz' | 'thermal';

export interface Camera {
  id: string;
  farm_id: string;
  name: string;
  camera_type: CameraType;
  stream_url: string;
  status: 'active' | 'inactive';
  heading_degrees: number | null;
  field_of_view_degrees: number | null;
  latitude: number | null;
  longitude: number | null;
  access: AccessLevel;
  has_credentials: boolean | null;
  username: string | null;
  created_at: string;
  updated_at: string;
}

export interface Collaborator {
  id: string;
  email: string;
  name: string;
  since: string;
  farm_ids: string[];
  camera_ids: string[];
}

export interface Invitation {
  id: string;
  email: string;
  status: string;
  farm_ids: string[];
  camera_ids: string[];
  expires_at: string;
  created_at: string;
  dev_accept_token?: string | null;
}
