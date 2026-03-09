// CanopyAI — Frontend TypeScript Models

export interface User {
  id: number;
  email: string;
  full_name: string;
  role: 'super_admin' | 'org_admin' | 'analyst' | 'viewer';
  org_id: number;
  is_verified: boolean;
  notify_email: boolean;
  notify_sms: boolean;
  timezone: string;
  phone?: string;
}

export interface Organization {
  id: number;
  name: string;
  slug: string;
  description?: string;
  org_type?: string;
  subscription_plan: 'starter' | 'professional' | 'enterprise';
  subscription_active: boolean;
  api_key_set: boolean;
  brand_primary_color: string;
  created_at: string;
}

export interface AreaOfInterest {
  id: number;
  name: string;
  description?: string;
  color: string;
  center_lat: number;
  center_lon: number;
  area_ha: number;
  country?: string;
  region?: string;
  monitoring_active: boolean;
  analysis_frequency_days: number;
  change_threshold_ha?: number;
  last_analysis_at?: string;
  current_forest_cover_pct?: number;
  current_risk_level?: 'low' | 'medium' | 'high' | 'critical';
  baseline_date?: string;
  created_at: string;
}

export interface Analysis {
  id: number;
  area_id: number;
  analysis_date: string;
  status: 'pending' | 'processing' | 'completed' | 'failed';
  satellite: string;
  image_id?: string;
  cloud_cover_pct?: number;
  forest_ha?: number;
  degraded_forest_ha?: number;
  agriculture_ha?: number;
  urban_ha?: number;
  water_ha?: number;
  bare_soil_ha?: number;
  forest_cover_pct?: number;
  forest_change_ha?: number;
  forest_change_pct?: number;
  deforestation_ha?: number;
  degradation_ha?: number;
  new_deforestation_geojson?: any;
  ndvi_mean?: number;
  evi_mean?: number;
  risk_level?: string;
  risk_score?: number;
  predicted_loss_30d_ha?: number;
  predicted_loss_90d_ha?: number;
  confidence_score?: number;
  model_version?: string;
  classified_image_url?: string;
  change_map_url?: string;
}

export interface Alert {
  id: number;
  area_id: number;
  analysis_id?: number;
  title: string;
  description: string;
  severity: 'critical' | 'warning' | 'information';
  status: 'active' | 'acknowledged' | 'resolved';
  change_ha?: number;
  change_type?: string;
  affected_geojson?: any;
  thumbnail_url?: string;
  acknowledged_at?: string;
  resolved_at?: string;
  resolution_notes?: string;
  notifications_sent?: string[];
  created_at: string;
}

export interface Report {
  id: number;
  title: string;
  report_type: 'monthly' | 'quarterly' | 'annual' | 'incident' | 'custom' | 'mrv';
  status: 'generating' | 'ready' | 'failed';
  period_start: string;
  period_end: string;
  pdf_url?: string;
  file_size_bytes?: number;
  summary?: ReportSummary;
  created_at: string;
}

export interface ReportSummary {
  total_area_ha: number;
  deforestation_ha: number;
  active_alerts: number;
  analyses_count: number;
}

export interface DashboardData {
  stats: DashboardStats;
  areas: AreaSummary[];
  active_alerts: AlertSummary[];
  trend: TrendPoint[];
}

export interface DashboardStats {
  total_areas: number;
  total_area_ha: number;
  active_alerts: number;
  deforestation_30d_ha: number;
  avg_forest_cover_pct: number;
  critical_areas: number;
  analyses_30d: number;
}

export interface AreaSummary {
  id: number;
  name: string;
  color: string;
  area_ha: number;
  center_lat: number;
  center_lon: number;
  forest_cover_pct?: number;
  risk_level?: string;
  last_analysis_at?: string;
  monitoring_active: boolean;
}

export interface AlertSummary {
  id: number;
  title: string;
  severity: string;
  area_id: number;
  change_ha?: number;
  change_type?: string;
  created_at: string;
}

export interface TrendPoint {
  date: string;
  value: number;
}

export interface AuthResponse {
  access_token: string;
  refresh_token: string;
  token_type: string;
  user_id: number;
  org_id: number;
  role: string;
}

export interface NotificationConfig {
  id: number;
  channel: 'email' | 'sms' | 'slack' | 'webhook';
  is_active: boolean;
  email_addresses?: string[];
  phone_numbers?: string[];
  slack_webhook_url?: boolean;
  webhook_url?: boolean;
  alert_severities: string[];
}

export interface BillingStatus {
  subscription_plan: string;
  subscription_active: boolean;
  stripe_customer_id: boolean;
  trial_ends_at?: string;
}
