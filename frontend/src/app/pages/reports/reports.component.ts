// CanopyAI — Reports Page
import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../services/api.service';
import { Report } from '../../models/models';

@Component({
  selector: 'app-reports',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <div class="page">
      <div class="page-header" style="display:flex;align-items:center;justify-content:space-between">
        <div>
          <h1 class="page-title">Reports</h1>
          <p class="page-sub">Automated monitoring reports for donors, stakeholders and carbon registries</p>
        </div>
        <button class="btn btn-primary" (click)="showModal = true">+ Generate Report</button>
      </div>

      <div class="loading-center" *ngIf="loading"><div class="spinner"></div></div>

      <!-- Reports grid -->
      <div *ngIf="!loading">
        <div *ngIf="reports.length === 0" class="card">
          <div class="empty-state">
            <div class="empty-state-icon">📄</div>
            <div class="empty-state-title">No reports yet</div>
            <div class="empty-state-sub">Generate your first monitoring report to share with donors and stakeholders.</div>
            <button class="btn btn-primary" style="margin-top:20px" (click)="showModal = true">Generate First Report</button>
          </div>
        </div>

        <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:16px" *ngIf="reports.length > 0">
          <div class="card report-card" *ngFor="let report of reports">
            <div class="report-header">
              <div class="report-type-badge">{{ report.report_type }}</div>
              <span class="badge" [class]="'badge-report-' + report.status">{{ report.status }}</span>
            </div>
            <h3 class="report-title">{{ report.title }}</h3>
            <div class="report-period">
              📅 {{ report.period_start | date:'MMM d, y' }} → {{ report.period_end | date:'MMM d, y' }}
            </div>

            <div class="report-summary" *ngIf="report.summary">
              <div class="report-summary-item">
                <span class="report-summary-label">Area Monitored</span>
                <span>{{ report.summary.total_area_ha | number:'1.0-0' }} ha</span>
              </div>
              <div class="report-summary-item">
                <span class="report-summary-label">Deforestation</span>
                <span [style.color]="report.summary.deforestation_ha > 0 ? 'var(--red)' : 'var(--green)'">
                  {{ report.summary.deforestation_ha | number:'1.1-1' }} ha
                </span>
              </div>
              <div class="report-summary-item">
                <span class="report-summary-label">Alerts</span>
                <span>{{ report.summary.active_alerts }}</span>
              </div>
            </div>

            <div class="report-meta">
              Generated {{ report.created_at | date:'MMM d, y' }}
              <span *ngIf="report.file_size_bytes"> · {{ formatBytes(report.file_size_bytes) }}</span>
            </div>

            <div class="report-actions">
              <a *ngIf="report.pdf_url" [href]="report.pdf_url" target="_blank"
                 class="btn btn-primary btn-sm" download>⬇ Download PDF</a>
              <span *ngIf="report.status === 'generating'" class="generating-label">
                <div class="spinner" style="width:14px;height:14px;border-width:2px"></div>
                Generating...
              </span>
              <span *ngIf="report.status === 'failed'" class="failed-label">Generation failed</span>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- Generate Report Modal -->
    <div class="modal-backdrop" *ngIf="showModal" (click)="showModal = false">
      <div class="modal" (click)="$event.stopPropagation()">
        <div class="modal-header">
          <h2>Generate Report</h2>
          <button class="modal-close" (click)="showModal = false">×</button>
        </div>
        <div class="modal-body">
          <div class="alert-banner error" *ngIf="createError">{{ createError }}</div>

          <div class="form-group">
            <label class="form-label">Report Title *</label>
            <input class="form-control" [(ngModel)]="newReport.title" placeholder="e.g. Monthly Monitoring Report — January 2025">
          </div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:14px">
            <div class="form-group">
              <label class="form-label">Report Type</label>
              <select class="form-control" [(ngModel)]="newReport.report_type">
                <option value="monthly">Monthly</option>
                <option value="quarterly">Quarterly</option>
                <option value="annual">Annual</option>
                <option value="incident">Incident</option>
                <option value="mrv">Carbon MRV</option>
                <option value="custom">Custom</option>
              </select>
            </div>
            <div></div>
          </div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:14px">
            <div class="form-group">
              <label class="form-label">Period Start *</label>
              <input class="form-control" type="date" [(ngModel)]="newReport.period_start">
            </div>
            <div class="form-group">
              <label class="form-label">Period End *</label>
              <input class="form-control" type="date" [(ngModel)]="newReport.period_end">
            </div>
          </div>

          <div class="info-box">
            <strong>What's included:</strong> Forest cover trends, land cover analysis, all deforestation events,
            alerts, vegetation indices, AI risk predictions, and methodology documentation.
            Generated as a professional PDF ready for donors, boards and regulators.
          </div>
        </div>
        <div class="modal-footer">
          <button class="btn btn-outline" (click)="showModal = false">Cancel</button>
          <button class="btn btn-primary" (click)="createReport()" [disabled]="creating || !newReport.title || !newReport.period_start || !newReport.period_end">
            <span *ngIf="!creating">Generate PDF</span>
            <span *ngIf="creating" class="spinner" style="width:16px;height:16px;border-width:2px;border-top-color:#060c08"></span>
          </button>
        </div>
      </div>
    </div>
  `,
  styles: [`
    .report-card { display:flex;flex-direction:column;gap:10px; }
    .report-header { display:flex;align-items:center;justify-content:space-between; }
    .report-type-badge { font-size:9px;letter-spacing:0.1em;text-transform:uppercase;color:var(--green);font-family:monospace;background:rgba(74,222,128,0.08);border:1px solid rgba(74,222,128,0.2);padding:3px 8px;border-radius:4px; }
    .report-title  { font-size:14px;font-weight:600;line-height:1.4; }
    .report-period { font-size:12px;color:var(--text-muted); }
    .report-summary { display:grid;grid-template-columns:repeat(3,1fr);gap:8px;background:rgba(74,222,128,0.03);border:1px solid var(--border);border-radius:8px;padding:10px; }
    .report-summary-item { display:flex;flex-direction:column;gap:2px;text-align:center; }
    .report-summary-label { font-size:9px;text-transform:uppercase;letter-spacing:0.06em;color:var(--text-muted);font-family:monospace; }
    .report-meta { font-size:11px;color:var(--text-muted); }
    .report-actions { display:flex;align-items:center;gap:8px; }
    .generating-label { display:flex;align-items:center;gap:8px;font-size:12px;color:var(--text-muted); }
    .failed-label { font-size:12px;color:var(--red); }
    .badge-report-generating { background:rgba(59,130,246,0.1);color:#93c5fd;border:1px solid rgba(59,130,246,0.2);padding:3px 8px;border-radius:4px;font-size:10px;font-weight:600;text-transform:uppercase;letter-spacing:0.06em; }
    .badge-report-ready   { background:rgba(74,222,128,0.1);color:var(--green);border:1px solid rgba(74,222,128,0.2);padding:3px 8px;border-radius:4px;font-size:10px;font-weight:600;text-transform:uppercase;letter-spacing:0.06em; }
    .badge-report-failed  { background:rgba(239,68,68,0.1);color:var(--red);border:1px solid rgba(239,68,68,0.2);padding:3px 8px;border-radius:4px;font-size:10px;font-weight:600;text-transform:uppercase;letter-spacing:0.06em; }
    .info-box { background:rgba(74,222,128,0.04);border:1px solid var(--border);border-radius:8px;padding:14px;font-size:13px;color:var(--text-dim);line-height:1.6; }
    .modal-backdrop { position:fixed;inset:0;background:rgba(0,0,0,0.7);z-index:100;display:flex;align-items:center;justify-content:center;padding:20px; }
    .modal { background:var(--bg-raised);border:1px solid var(--border-mid);border-radius:16px;width:560px;max-width:100%;max-height:90vh;overflow-y:auto; }
    .modal-header { display:flex;align-items:center;justify-content:space-between;padding:20px 24px;border-bottom:1px solid var(--border); }
    .modal-header h2 { font-size:18px;font-weight:700; }
    .modal-close { background:none;border:none;color:var(--text-muted);font-size:22px;cursor:pointer;line-height:1; }
    .modal-body { padding:24px; }
    .modal-footer { display:flex;gap:10px;justify-content:flex-end;padding:16px 24px;border-top:1px solid var(--border); }
  `],
})
export class ReportsComponent implements OnInit {
  reports: Report[] = [];
  loading = true;
  showModal = false;
  createError = '';
  creating = false;

  newReport = {
    title: '',
    report_type: 'monthly',
    period_start: '',
    period_end: '',
  };

  constructor(private api: ApiService) {}

  ngOnInit() {
    this.loadReports();
    // Set default dates: last month
    const now  = new Date();
    const last = new Date(now.getFullYear(), now.getMonth() - 1, 1);
    const end  = new Date(now.getFullYear(), now.getMonth(), 0);
    this.newReport.period_start = this.toDateStr(last);
    this.newReport.period_end   = this.toDateStr(end);
  }

  loadReports() {
    this.api.getReports().subscribe({
      next: (r) => { this.reports = r; this.loading = false; },
      error: ()  => { this.loading = false; },
    });
  }

  createReport() {
    if (!this.newReport.title) return;
    this.creating = true; this.createError = '';

    this.api.createReport({
      title:        this.newReport.title,
      report_type:  this.newReport.report_type,
      period_start: new Date(this.newReport.period_start).toISOString(),
      period_end:   new Date(this.newReport.period_end).toISOString(),
    }).subscribe({
      next: (r) => {
        this.reports.unshift(r);
        this.creating = false; this.showModal = false;
        this.pollReport(r.id);
      },
      error: (e: Error) => { this.createError = e.message; this.creating = false; },
    });
  }

  // Poll for report completion every 5s
  private pollReport(id: number) {
    const interval = setInterval(() => {
      this.api.getReport(id).subscribe({
        next: (r) => {
          const idx = this.reports.findIndex(x => x.id === id);
          if (idx >= 0) this.reports[idx] = r;
          if (r.status !== 'generating') clearInterval(interval);
        },
      });
    }, 5000);
    setTimeout(() => clearInterval(interval), 120_000); // stop after 2 min
  }

  formatBytes(bytes: number): string {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
    return `${(bytes / 1024 / 1024).toFixed(1)} MB`;
  }

  private toDateStr(d: Date): string {
    return d.toISOString().split('T')[0];
  }
}
