// CanopyAI — API Service
// Central HTTP client for all backend communication
import { Injectable } from '@angular/core';
import { HttpClient, HttpHeaders, HttpParams } from '@angular/common/http';
import { Observable, throwError } from 'rxjs';
import { catchError, tap } from 'rxjs/operators';
import { environment } from '../../environments/environment';
import {
  AuthResponse, User, Organization, AreaOfInterest,
  Analysis, Alert, Report, DashboardData,
  NotificationConfig, BillingStatus
} from '../models/models';

@Injectable({ providedIn: 'root' })
export class ApiService {

  private base = environment.apiUrl;

  constructor(private http: HttpClient) {}

  private headers(): HttpHeaders {
    const token = localStorage.getItem('access_token');
    return new HttpHeaders({
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    });
  }

  private get<T>(path: string, params?: any): Observable<T> {
    let httpParams = new HttpParams();
    if (params) {
      Object.entries(params).forEach(([k, v]) => {
        if (v !== undefined && v !== null) httpParams = httpParams.set(k, String(v));
      });
    }
    return this.http.get<T>(`${this.base}${path}`, {
      headers: this.headers(), params: httpParams
    }).pipe(catchError(this.handleError));
  }

  private post<T>(path: string, body: any): Observable<T> {
    return this.http.post<T>(`${this.base}${path}`, body, {
      headers: this.headers()
    }).pipe(catchError(this.handleError));
  }

  private patch<T>(path: string, body: any): Observable<T> {
    return this.http.patch<T>(`${this.base}${path}`, body, {
      headers: this.headers()
    }).pipe(catchError(this.handleError));
  }

  private delete<T>(path: string): Observable<T> {
    return this.http.delete<T>(`${this.base}${path}`, {
      headers: this.headers()
    }).pipe(catchError(this.handleError));
  }

  // ── AUTH ──────────────────────────────────
  register(payload: {
    full_name: string; email: string; password: string;
    org_name: string; org_type?: string;
  }): Observable<AuthResponse> {
    return this.post<AuthResponse>('/auth/register', payload).pipe(
      tap(r => this.storeTokens(r))
    );
  }

  login(email: string, password: string): Observable<AuthResponse> {
    return this.post<AuthResponse>('/auth/login', { email, password }).pipe(
      tap(r => this.storeTokens(r))
    );
  }

  refreshToken(): Observable<AuthResponse> {
    const refresh = localStorage.getItem('refresh_token');
    return this.post<AuthResponse>('/auth/refresh', { refresh_token: refresh }).pipe(
      tap(r => this.storeTokens(r))
    );
  }

  getMe(): Observable<User> {
    return this.get<User>('/auth/me');
  }

  logout(): void {
    localStorage.removeItem('access_token');
    localStorage.removeItem('refresh_token');
    localStorage.removeItem('user');
  }

  isLoggedIn(): boolean {
    return !!localStorage.getItem('access_token');
  }

  private storeTokens(r: AuthResponse): void {
    localStorage.setItem('access_token', r.access_token);
    localStorage.setItem('refresh_token', r.refresh_token);
  }

  // ── DASHBOARD ─────────────────────────────
  getDashboard(): Observable<DashboardData> {
    return this.get<DashboardData>('/dashboard');
  }

  // ── AREAS ─────────────────────────────────
  getAreas(): Observable<AreaOfInterest[]> {
    return this.get<AreaOfInterest[]>('/areas');
  }

  getArea(id: number): Observable<AreaOfInterest> {
    return this.get<AreaOfInterest>(`/areas/${id}`);
  }

  createArea(data: {
    name: string;
    description?: string;
    geometry_geojson: any;
    color?: string;
    monitoring_active?: boolean;
    analysis_frequency_days?: number;
    change_threshold_ha?: number;
  }): Observable<AreaOfInterest> {
    return this.post<AreaOfInterest>('/areas', data);
  }

  updateArea(id: number, data: Partial<AreaOfInterest>): Observable<AreaOfInterest> {
    return this.patch<AreaOfInterest>(`/areas/${id}`, data);
  }

  deleteArea(id: number): Observable<void> {
    return this.delete<void>(`/areas/${id}`);
  }

  triggerAnalysis(areaId: number): Observable<{ task_id: string; status: string }> {
    return this.post(`/areas/${areaId}/analyze`, {});
  }

  getAreaAnalyses(areaId: number, limit = 20): Observable<Analysis[]> {
    return this.get<Analysis[]>(`/areas/${areaId}/analyses`, { limit });
  }

  // ── ANALYSES ──────────────────────────────
  getAnalyses(params?: {
    area_id?: number; status?: string; limit?: number; offset?: number;
  }): Observable<Analysis[]> {
    return this.get<Analysis[]>('/analyses', params);
  }

  getAnalysis(id: number): Observable<Analysis> {
    return this.get<Analysis>(`/analyses/${id}`);
  }

  // ── ALERTS ────────────────────────────────
  getAlerts(params?: {
    status?: string; severity?: string; area_id?: number;
    limit?: number; offset?: number;
  }): Observable<Alert[]> {
    return this.get<Alert[]>('/alerts', params);
  }

  getAlert(id: number): Observable<Alert> {
    return this.get<Alert>(`/alerts/${id}`);
  }

  acknowledgeAlert(id: number, notes?: string): Observable<Alert> {
    return this.post<Alert>(`/alerts/${id}/acknowledge`, { notes });
  }

  resolveAlert(id: number, notes?: string): Observable<Alert> {
    return this.post<Alert>(`/alerts/${id}/resolve`, { notes });
  }

  // ── REPORTS ───────────────────────────────
  getReports(): Observable<Report[]> {
    return this.get<Report[]>('/reports');
  }

  getReport(id: number): Observable<Report> {
    return this.get<Report>(`/reports/${id}`);
  }

  createReport(data: {
    title: string;
    report_type: string;
    period_start: string;
    period_end: string;
    area_ids?: number[];
  }): Observable<Report> {
    return this.post<Report>('/reports', data);
  }

  // ── ORGANIZATIONS ─────────────────────────
  getMyOrg(): Observable<Organization> {
    return this.get<Organization>('/organizations/me');
  }

  updateMyOrg(data: Partial<Organization>): Observable<Organization> {
    return this.patch<Organization>('/organizations/me', data);
  }

  regenerateApiKey(): Observable<{ api_key: string }> {
    return this.post<{ api_key: string }>('/organizations/me/api-key', {});
  }

  getNotificationConfigs(): Observable<NotificationConfig[]> {
    return this.get<NotificationConfig[]>('/organizations/me/notifications');
  }

  createNotificationConfig(data: {
    channel: string;
    email_addresses?: string[];
    phone_numbers?: string[];
    slack_webhook_url?: string;
    webhook_url?: string;
    alert_severities?: string[];
  }): Observable<NotificationConfig> {
    return this.post<NotificationConfig>('/organizations/me/notifications', data);
  }

  deleteNotificationConfig(id: number): Observable<void> {
    return this.delete<void>(`/organizations/me/notifications/${id}`);
  }

  // ── USERS ─────────────────────────────────
  getOrgUsers(): Observable<User[]> {
    return this.get<User[]>('/users');
  }

  updateProfile(data: Partial<User>): Observable<User> {
    return this.patch<User>('/users/me', data);
  }

  changePassword(current_password: string, new_password: string): Observable<any> {
    return this.post('/users/me/change-password', { current_password, new_password });
  }

  // ── BILLING ───────────────────────────────
  getBillingStatus(): Observable<BillingStatus> {
    return this.get<BillingStatus>('/billing/status');
  }

  subscribe(plan: string, payment_method_id?: string): Observable<any> {
    return this.post('/billing/subscribe', { plan, payment_method_id });
  }

  changePlan(new_plan: string): Observable<any> {
    return this.post('/billing/change-plan', { new_plan });
  }

  cancelSubscription(): Observable<any> {
    return this.post('/billing/cancel', {});
  }

  getBillingPortalUrl(): Observable<{ url: string }> {
    return this.get<{ url: string }>('/billing/portal');
  }

  // ── ERROR HANDLER ─────────────────────────
  private handleError(error: any): Observable<never> {
    let message = 'An unexpected error occurred';
    if (error.error?.detail) {
      message = Array.isArray(error.error.detail)
        ? error.error.detail.map((d: any) => d.msg).join(', ')
        : error.error.detail;
    } else if (error.status === 0) {
      message = 'Cannot connect to server. Is the backend running?';
    } else if (error.status === 401) {
      localStorage.removeItem('access_token');
      window.location.href = '/auth/login';
    }
    return throwError(() => new Error(message));
  }
}
