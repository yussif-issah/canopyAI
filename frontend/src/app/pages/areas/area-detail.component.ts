// CanopyAI — Area Detail Page
import { Component, OnInit, OnDestroy, AfterViewInit, ElementRef, ViewChild } from '@angular/core';
import { CommonModule, DecimalPipe, DatePipe } from '@angular/common';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { ApiService } from '../../services/api.service';
import { AreaOfInterest, Analysis } from '../../models/models';

declare const L: any;
declare const Chart: any;

@Component({
  selector: 'app-area-detail',
  standalone: true,
  imports: [CommonModule, RouterLink, DecimalPipe, DatePipe],
  template: `
    <div class="page" *ngIf="area">
      <!-- Header -->
      <div class="page-header">
        <a routerLink="/areas" style="font-size:13px;color:var(--text-muted);text-decoration:none;display:inline-flex;align-items:center;gap:4px;margin-bottom:10px">
          ← Back to Areas
        </a>
        <div style="display:flex;align-items:center;justify-content:space-between">
          <div style="display:flex;align-items:center;gap:12px">
            <div [style.background]="area.color" style="width:14px;height:14px;border-radius:50%;flex-shrink:0"></div>
            <div>
              <h1 class="page-title">{{ area.name }}</h1>
              <p class="page-sub">{{ area.area_ha | number:'1.0-0' }} ha
                <span *ngIf="area.country"> · {{ area.country }}</span>
                · Monitoring since {{ area.baseline_date | date:'MMM yyyy' }}
              </p>
            </div>
          </div>
          <div style="display:flex;gap:10px">
            <button class="btn btn-outline" (click)="triggerAnalysis()" [disabled]="analyzing">
              {{ analyzing ? '⏳ Queued...' : '🛰 Run Analysis' }}
            </button>
            <span class="badge" [class]="'badge-' + (area.current_risk_level || 'low')">
              {{ area.current_risk_level || 'N/A' }} risk
            </span>
          </div>
        </div>
      </div>

      <!-- Key Stats Row -->
      <div class="stat-grid" style="margin-bottom:24px">
        <div class="stat-card">
          <div class="stat-label">Forest Cover</div>
          <div class="stat-value green">{{ area.current_forest_cover_pct != null ? (area.current_forest_cover_pct | number:'1.0-1') + '%' : '—' }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">Total Area</div>
          <div class="stat-value">{{ area.area_ha | number:'1.0-0' }} ha</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">Analyses Run</div>
          <div class="stat-value">{{ analyses.length }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">Last Analysis</div>
          <div class="stat-value" style="font-size:16px">{{ area.last_analysis_at ? (area.last_analysis_at | date:'MMM d') : 'Never' }}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">Alert Threshold</div>
          <div class="stat-value" style="font-size:18px">{{ area.change_threshold_ha || 5 }} ha</div>
        </div>
      </div>

      <!-- Charts row -->
      <div class="grid-2" style="margin-bottom:24px">
        <div class="card">
          <div class="section-header"><span class="section-title">Forest Cover History</span></div>
          <canvas #coverChart style="max-height:200px"></canvas>
          <div *ngIf="!analyses.length" class="empty-state" style="padding:30px">
            <div class="empty-state-sub">No analyses yet</div>
          </div>
        </div>
        <div class="card">
          <div class="section-header"><span class="section-title">Vegetation Index (NDVI)</span></div>
          <canvas #ndviChart style="max-height:200px"></canvas>
        </div>
      </div>

      <!-- Latest analysis detail + analysis list -->
      <div class="grid-2">
        <!-- Latest analysis breakdown -->
        <div class="card" *ngIf="latestAnalysis">
          <div class="section-header">
            <span class="section-title">Latest Analysis</span>
            <span style="font-size:11px;color:var(--text-muted)">{{ latestAnalysis.analysis_date | date:'MMM d, y HH:mm' }}</span>
          </div>
          <div class="lc-grid">
            <div class="lc-item" *ngFor="let cls of landCoverItems">
              <div class="lc-swatch" [style.background]="cls.color"></div>
              <div class="lc-label">{{ cls.label }}</div>
              <div class="lc-val">{{ cls.value | number:'1.0-1' }} ha</div>
            </div>
          </div>
          <div class="divider"></div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:12px">
            <div class="mini-stat">
              <div class="mini-label">Risk Score</div>
              <div class="mini-val" [class]="'risk-' + (latestAnalysis.risk_level || 'low')">
                {{ latestAnalysis.risk_score != null ? (latestAnalysis.risk_score * 100 | number:'1.0-0') + '%' : '—' }}
              </div>
            </div>
            <div class="mini-stat">
              <div class="mini-label">30d Predicted Loss</div>
              <div class="mini-val risk-high">{{ latestAnalysis.predicted_loss_30d_ha != null ? (latestAnalysis.predicted_loss_30d_ha | number:'1.1-1') + ' ha' : '—' }}</div>
            </div>
            <div class="mini-stat">
              <div class="mini-label">NDVI</div>
              <div class="mini-val">{{ latestAnalysis.ndvi_mean != null ? (latestAnalysis.ndvi_mean | number:'1.3-3') : '—' }}</div>
            </div>
            <div class="mini-stat">
              <div class="mini-label">Confidence</div>
              <div class="mini-val">{{ latestAnalysis.confidence_score != null ? (latestAnalysis.confidence_score * 100 | number:'1.0-0') + '%' : '—' }}</div>
            </div>
          </div>
        </div>

        <!-- Analysis History table -->
        <div class="card" style="padding:0;overflow:hidden">
          <div style="padding:16px 20px;border-bottom:1px solid var(--border)">
            <span class="section-title">Analysis History</span>
          </div>
          <div style="overflow-y:auto;max-height:340px">
            <table>
              <thead><tr>
                <th>Date</th><th>Forest</th><th>Change</th><th>Risk</th><th>Status</th>
              </tr></thead>
              <tbody>
                <tr *ngFor="let a of analyses">
                  <td class="mono" style="font-size:12px">{{ a.analysis_date | date:'MMM d, y' }}</td>
                  <td>{{ a.forest_cover_pct != null ? (a.forest_cover_pct | number:'1.0-1') + '%' : '—' }}</td>
                  <td [style.color]="(a.forest_change_ha || 0) < 0 ? 'var(--red)' : 'var(--green)'">
                    {{ a.forest_change_ha != null ? ((a.forest_change_ha > 0 ? '+' : '') + (a.forest_change_ha | number:'1.1-1') + ' ha') : '—' }}
                  </td>
                  <td><span class="badge" [class]="'badge-' + (a.risk_level || 'low')">{{ a.risk_level || '—' }}</span></td>
                  <td><span class="badge" [class]="'badge-' + a.status">{{ a.status }}</span></td>
                </tr>
                <tr *ngIf="analyses.length === 0">
                  <td colspan="5" style="text-align:center;color:var(--text-muted);padding:30px">No analyses yet</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>

    <div class="loading-center" *ngIf="loading"><div class="spinner"></div></div>
  `,
  styles: [`
    .lc-grid { display:grid;grid-template-columns:repeat(3,1fr);gap:8px;margin-bottom:16px; }
    .lc-item { display:flex;flex-direction:column;align-items:center;background:rgba(74,222,128,0.03);border:1px solid var(--border);border-radius:8px;padding:10px; }
    .lc-swatch { width:16px;height:16px;border-radius:4px;margin-bottom:6px; }
    .lc-label { font-size:9px;letter-spacing:0.06em;text-transform:uppercase;color:var(--text-muted);text-align:center; }
    .lc-val   { font-size:13px;font-weight:600;margin-top:2px; }
    .mini-stat { background:rgba(74,222,128,0.03);border:1px solid var(--border);border-radius:8px;padding:10px; }
    .mini-label { font-size:9px;letter-spacing:0.06em;text-transform:uppercase;color:var(--text-muted);margin-bottom:4px; }
    .mini-val { font-size:16px;font-weight:700; }
    .badge-pending { background:rgba(234,179,8,0.1);color:#fbbf24; }
    .badge-processing { background:rgba(59,130,246,0.1);color:#93c5fd; }
    .badge-completed { background:rgba(74,222,128,0.1);color:var(--green); }
    .badge-failed { background:rgba(239,68,68,0.1);color:var(--red); }
  `],
})
export class AreaDetailComponent implements OnInit, OnDestroy {
  @ViewChild('coverChart') coverChartRef!: ElementRef;
  @ViewChild('ndviChart')  ndviChartRef!: ElementRef;

  area: AreaOfInterest | null = null;
  analyses: Analysis[] = [];
  loading   = true;
  analyzing = false;
  coverChart: any; ndviChart: any;

  get latestAnalysis(): Analysis | null {
    return this.analyses.find(a => a.status === 'completed') || null;
  }

  get landCoverItems() {
    if (!this.latestAnalysis) return [];
    const a = this.latestAnalysis;
    return [
      { label: 'Forest',     value: a.forest_ha || 0,          color: '#16a34a' },
      { label: 'Degraded',   value: a.degraded_forest_ha || 0, color: '#65a30d' },
      { label: 'Agriculture',value: a.agriculture_ha || 0,     color: '#eab308' },
      { label: 'Urban',      value: a.urban_ha || 0,           color: '#64748b' },
      { label: 'Water',      value: a.water_ha || 0,           color: '#0ea5e9' },
      { label: 'Bare Soil',  value: a.bare_soil_ha || 0,       color: '#d97706' },
    ];
  }

  constructor(private api: ApiService, private route: ActivatedRoute) {}

  ngOnInit() {
    const id = +this.route.snapshot.params['id'];
    this.api.getArea(id).subscribe({ next: (a) => { this.area = a; this.loadAnalyses(id); }});
  }

  ngOnDestroy() {
    [this.coverChart, this.ndviChart].forEach(c => c?.destroy());
  }

  loadAnalyses(id: number) {
    this.api.getAreaAnalyses(id, 30).subscribe({
      next: (analyses) => {
        this.analyses = analyses;
        this.loading  = false;
        setTimeout(() => this.initCharts(), 100);
      },
      error: () => { this.loading = false; },
    });
  }

  triggerAnalysis() {
    if (!this.area) return;
    this.analyzing = true;
    this.api.triggerAnalysis(this.area.id).subscribe({
      next: () => setTimeout(() => this.analyzing = false, 5000),
      error: () => { this.analyzing = false; },
    });
  }

  private initCharts() {
    const completed = this.analyses.filter(a => a.status === 'completed').reverse();
    if (!completed.length) return;

    const labels = completed.map(a => new Date(a.analysis_date).toLocaleDateString('en', { month:'short', day:'numeric' }));
    const common = { responsive: true, maintainAspectRatio: false,
      plugins: { legend: { display: false } },
      scales: {
        x: { grid: { color: 'rgba(74,222,128,0.05)' }, ticks: { color: '#5a7060', font: { size: 10 } } },
        y: { grid: { color: 'rgba(74,222,128,0.05)' }, ticks: { color: '#5a7060', font: { size: 10 } } },
      }
    };

    if (this.coverChartRef) {
      if (this.coverChart) this.coverChart.destroy();
      this.coverChart = new Chart(this.coverChartRef.nativeElement.getContext('2d'), {
        type: 'line',
        data: { labels, datasets: [{ label: 'Forest Cover %', data: completed.map(a => a.forest_cover_pct || 0), borderColor: '#4ade80', backgroundColor: 'rgba(74,222,128,0.08)', fill: true, tension: 0.4, borderWidth: 2, pointRadius: 3 }] },
        options: { ...common, scales: { ...common.scales, y: { ...common.scales.y, min: 0, max: 100 } } },
      });
    }

    if (this.ndviChartRef) {
      if (this.ndviChart) this.ndviChart.destroy();
      this.ndviChart = new Chart(this.ndviChartRef.nativeElement.getContext('2d'), {
        type: 'line',
        data: { labels, datasets: [{ label: 'NDVI', data: completed.map(a => a.ndvi_mean || 0), borderColor: '#22c55e', backgroundColor: 'rgba(34,197,94,0.08)', fill: true, tension: 0.4, borderWidth: 2, pointRadius: 3 }] },
        options: { ...common, scales: { ...common.scales, y: { ...common.scales.y, min: -0.2, max: 1 } } },
      });
    }
  }
}
