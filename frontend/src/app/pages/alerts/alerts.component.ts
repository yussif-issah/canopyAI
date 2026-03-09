// CanopyAI — Alerts Page
import { Component, OnInit } from '@angular/core';
import { CommonModule, DatePipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../services/api.service';
import { Alert } from '../../models/models';

@Component({
  selector: 'app-alerts',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <div class="page">
      <div class="page-header" style="display:flex;align-items:center;justify-content:space-between">
        <div>
          <h1 class="page-title">Alerts</h1>
          <p class="page-sub">Deforestation events, risk warnings and vegetation anomalies</p>
        </div>
        <div style="display:flex;gap:8px">
          <span class="badge badge-critical" *ngIf="criticalCount > 0">{{ criticalCount }} critical</span>
          <span class="badge badge-warning"  *ngIf="warningCount > 0">{{ warningCount }} warning</span>
        </div>
      </div>

      <!-- Filters -->
      <div class="card card-sm" style="display:flex;gap:12px;align-items:center;margin-bottom:20px;flex-wrap:wrap">
        <div style="display:flex;align-items:center;gap:8px">
          <label style="font-size:11px;color:var(--text-muted);text-transform:uppercase;letter-spacing:0.06em;font-family:monospace">Status</label>
          <select class="form-control" style="width:auto;padding:6px 10px;font-size:13px" [(ngModel)]="filterStatus" (change)="applyFilters()">
            <option value="">All</option>
            <option value="active">Active</option>
            <option value="acknowledged">Acknowledged</option>
            <option value="resolved">Resolved</option>
          </select>
        </div>
        <div style="display:flex;align-items:center;gap:8px">
          <label style="font-size:11px;color:var(--text-muted);text-transform:uppercase;letter-spacing:0.06em;font-family:monospace">Severity</label>
          <select class="form-control" style="width:auto;padding:6px 10px;font-size:13px" [(ngModel)]="filterSeverity" (change)="applyFilters()">
            <option value="">All</option>
            <option value="critical">Critical</option>
            <option value="warning">Warning</option>
            <option value="information">Information</option>
          </select>
        </div>
        <div style="margin-left:auto;font-size:12px;color:var(--text-muted)">
          {{ filtered.length }} alert{{ filtered.length !== 1 ? 's' : '' }}
        </div>
      </div>

      <div class="loading-center" *ngIf="loading"><div class="spinner"></div></div>

      <!-- Alerts list -->
      <div *ngIf="!loading">
        <div *ngIf="filtered.length === 0" class="card">
          <div class="empty-state">
            <div class="empty-state-icon">✅</div>
            <div class="empty-state-title">No alerts found</div>
            <div class="empty-state-sub">{{ filterStatus || filterSeverity ? 'Try adjusting filters' : 'All forests are looking healthy!' }}</div>
          </div>
        </div>

        <div class="alert-list" *ngIf="filtered.length > 0">
          <div class="alert-card" *ngFor="let alert of filtered"
               [class.critical]="alert.severity === 'critical'"
               [class.warning]="alert.severity === 'warning'"
               [class.resolved]="alert.status === 'resolved'">
            <div class="alert-card-header">
              <div style="display:flex;align-items:center;gap:10px">
                <span class="badge" [class]="'badge-' + alert.severity">{{ alert.severity }}</span>
                <span class="badge" [class]="'badge-' + alert.status">{{ alert.status }}</span>
                <span class="alert-type">{{ alert.change_type }}</span>
              </div>
              <span class="alert-time mono">{{ alert.created_at | date:'MMM d, y · HH:mm' }}</span>
            </div>

            <h3 class="alert-title">{{ alert.title }}</h3>
            <p class="alert-desc">{{ alert.description }}</p>

            <div class="alert-meta-row" *ngIf="alert.change_ha">
              <div class="alert-meta-item">
                <span class="alert-meta-label">Area Affected</span>
                <span class="alert-meta-val">{{ alert.change_ha | number:'1.1-1' }} ha</span>
              </div>
              <div class="alert-meta-item" *ngIf="alert.notifications_sent?.length">
                <span class="alert-meta-label">Notifications Sent</span>
                <span class="alert-meta-val">{{ alert.notifications_sent?.join(', ') }}</span>
              </div>
              <div class="alert-meta-item" *ngIf="alert.acknowledged_at">
                <span class="alert-meta-label">Acknowledged</span>
                <span class="alert-meta-val">{{ alert.acknowledged_at | date:'MMM d, HH:mm' }}</span>
              </div>
            </div>

            <div class="alert-resolution" *ngIf="alert.resolution_notes">
              <span class="mono" style="font-size:11px;color:var(--text-muted)">Resolution note:</span>
              {{ alert.resolution_notes }}
            </div>

            <!-- Actions -->
            <div class="alert-actions" *ngIf="alert.status !== 'resolved'">
              <button class="btn btn-outline btn-sm" *ngIf="alert.status === 'active'"
                      (click)="openResolutionModal(alert, 'acknowledge')">Acknowledge</button>
              <button class="btn btn-primary btn-sm"
                      (click)="openResolutionModal(alert, 'resolve')">Mark Resolved</button>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- Resolution Modal -->
    <div class="modal-backdrop" *ngIf="resolutionModal.open" (click)="closeResolutionModal()">
      <div class="modal modal-sm" (click)="$event.stopPropagation()">
        <div class="modal-header">
          <h2>{{ resolutionModal.action === 'acknowledge' ? 'Acknowledge Alert' : 'Resolve Alert' }}</h2>
          <button class="modal-close" (click)="closeResolutionModal()">×</button>
        </div>
        <div class="modal-body">
          <p style="font-size:13px;color:var(--text-dim);margin-bottom:16px">
            {{ resolutionModal.alert?.title }}
          </p>
          <div class="form-group">
            <label class="form-label">Resolution Notes (optional)</label>
            <textarea class="form-control" [(ngModel)]="resolutionModal.notes" rows="3"
                      placeholder="What action was taken? What did field teams find?"></textarea>
          </div>
        </div>
        <div class="modal-footer">
          <button class="btn btn-outline" (click)="closeResolutionModal()">Cancel</button>
          <button class="btn btn-primary" (click)="submitResolution()">
            {{ resolutionModal.action === 'acknowledge' ? 'Acknowledge' : 'Mark Resolved' }}
          </button>
        </div>
      </div>
    </div>
  `,
  styles: [`
    .alert-list { display:flex;flex-direction:column;gap:12px; }
    .alert-card {
      background:var(--bg-card);border:1px solid var(--border);border-radius:12px;padding:20px;
      border-left-width:3px;border-left-color:var(--border);transition:border-color 0.2s;
    }
    .alert-card.critical { border-left-color:var(--red); }
    .alert-card.warning  { border-left-color:var(--orange); }
    .alert-card.resolved { opacity:0.6; }
    .alert-card-header { display:flex;align-items:center;justify-content:space-between;margin-bottom:10px;flex-wrap:wrap;gap:8px; }
    .alert-type { font-size:11px;color:var(--text-muted);font-family:monospace;text-transform:uppercase;letter-spacing:0.06em; }
    .alert-time { font-size:11px;color:var(--text-muted); }
    .alert-title { font-size:15px;font-weight:600;margin-bottom:6px; }
    .alert-desc  { font-size:13px;color:var(--text-dim);line-height:1.6;margin-bottom:14px; }
    .alert-meta-row { display:flex;gap:20px;flex-wrap:wrap;margin-bottom:12px;padding:10px 12px;background:rgba(74,222,128,0.03);border-radius:6px;border:1px solid var(--border); }
    .alert-meta-item { display:flex;flex-direction:column;gap:2px; }
    .alert-meta-label { font-size:9px;text-transform:uppercase;letter-spacing:0.06em;color:var(--text-muted);font-family:monospace; }
    .alert-meta-val   { font-size:13px;font-weight:500; }
    .alert-resolution { font-size:13px;color:var(--text-dim);margin-bottom:12px;padding:10px;background:rgba(74,222,128,0.03);border-radius:6px; }
    .alert-actions { display:flex;gap:8px;margin-top:4px; }
    /* modal reuse from areas */
    .modal-backdrop { position:fixed;inset:0;background:rgba(0,0,0,0.7);z-index:100;display:flex;align-items:center;justify-content:center;padding:20px; }
    .modal { background:var(--bg-raised);border:1px solid var(--border-mid);border-radius:16px;width:480px;max-width:100%; }
    .modal-sm { width:460px; }
    .modal-header { display:flex;align-items:center;justify-content:space-between;padding:20px 24px;border-bottom:1px solid var(--border); }
    .modal-header h2 { font-size:18px;font-weight:700; }
    .modal-close { background:none;border:none;color:var(--text-muted);font-size:22px;cursor:pointer;line-height:1; }
    .modal-body { padding:24px; }
    .modal-footer { display:flex;gap:10px;justify-content:flex-end;padding:16px 24px;border-top:1px solid var(--border); }
  `],
})
export class AlertsComponent implements OnInit {
  alerts: Alert[] = [];
  filtered: Alert[] = [];
  loading = true;
  filterStatus   = 'active';
  filterSeverity = '';

  resolutionModal: {
    open: boolean; action: 'acknowledge' | 'resolve'; alert: Alert | null; notes: string;
  } = { open: false, action: 'resolve', alert: null, notes: '' };

  get criticalCount() { return this.filtered.filter(a => a.severity === 'critical' && a.status === 'active').length; }
  get warningCount()  { return this.filtered.filter(a => a.severity === 'warning'  && a.status === 'active').length; }

  constructor(private api: ApiService) {}

  ngOnInit() { this.loadAlerts(); }

  loadAlerts() {
    this.api.getAlerts({ limit: 100 }).subscribe({
      next: (alerts) => {
        this.alerts = alerts;
        this.applyFilters();
        this.loading = false;
      },
      error: () => { this.loading = false; },
    });
  }

  applyFilters() {
    this.filtered = this.alerts.filter(a =>
      (!this.filterStatus   || a.status   === this.filterStatus) &&
      (!this.filterSeverity || a.severity === this.filterSeverity)
    );
  }

  openResolutionModal(alert: Alert, action: 'acknowledge' | 'resolve') {
    this.resolutionModal = { open: true, action, alert, notes: '' };
  }

  closeResolutionModal() {
    this.resolutionModal = { open: false, action: 'resolve', alert: null, notes: '' };
  }

  submitResolution() {
    const { action, alert, notes } = this.resolutionModal;
    if (!alert) return;

    const obs = action === 'acknowledge'
      ? this.api.acknowledgeAlert(alert.id, notes)
      : this.api.resolveAlert(alert.id, notes);

    obs.subscribe({
      next: (updated) => {
        const idx = this.alerts.findIndex(a => a.id === alert.id);
        if (idx >= 0) this.alerts[idx] = updated;
        this.applyFilters();
        this.closeResolutionModal();
      },
    });
  }
}
