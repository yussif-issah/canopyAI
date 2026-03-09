// CanopyAI — Dashboard Page
import { Component, OnInit, AfterViewInit, OnDestroy, ElementRef, ViewChild } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterLink } from '@angular/router';
import { ApiService } from '../../services/api.service';
import { DashboardData, AreaSummary, AlertSummary } from '../../models/models';

declare const L: any;
declare const Chart: any;

@Component({
  selector: 'app-dashboard',
  standalone: true,
  imports: [CommonModule, RouterLink],
  template: `
    <div class="page">
      <!-- Header -->
      <div class="page-header" style="display:flex;align-items:center;justify-content:space-between">
        <div>
          <h1 class="page-title">Dashboard</h1>
          <p class="page-sub">
            <span class="live-dot"></span>
            &nbsp;Live forest monitoring · {{ lastUpdated }}
          </p>
        </div>
        <button class="btn btn-primary" routerLink="/areas">+ Add Area</button>
      </div>

      <!-- Loading -->
      <div class="loading-center" *ngIf="loading">
        <div class="spinner"></div>
      </div>

      <ng-container *ngIf="!loading && data">
        <!-- Stats -->
        <div class="stat-grid">
          <div class="stat-card">
            <div class="stat-label">Areas Monitored</div>
            <div class="stat-value">{{ data.stats.total_areas }}</div>
            <div class="stat-delta">{{ data.stats.total_area_ha | number:'1.0-0' }} ha total</div>
          </div>
          <div class="stat-card">
            <div class="stat-label">Active Alerts</div>
            <div class="stat-value" [class.red]="data.stats.active_alerts > 0">{{ data.stats.active_alerts }}</div>
            <div class="stat-delta">{{ data.stats.critical_areas }} critical areas</div>
          </div>
          <div class="stat-card">
            <div class="stat-label">Deforestation (30d)</div>
            <div class="stat-value" [class.red]="data.stats.deforestation_30d_ha > 0">
              {{ data.stats.deforestation_30d_ha | number:'1.1-1' }} ha
            </div>
            <div class="stat-delta">Last 30 days</div>
          </div>
          <div class="stat-card">
            <div class="stat-label">Avg Forest Cover</div>
            <div class="stat-value green">{{ data.stats.avg_forest_cover_pct }}%</div>
            <div class="stat-delta">Across all areas</div>
          </div>
          <div class="stat-card">
            <div class="stat-label">Analyses (30d)</div>
            <div class="stat-value">{{ data.stats.analyses_30d }}</div>
            <div class="stat-delta">Satellite passes processed</div>
          </div>
        </div>

        <!-- Map + Alerts side-by-side -->
        <div style="display:grid;grid-template-columns:1fr 360px;gap:20px;margin-bottom:24px">

          <!-- Map -->
          <div class="card" style="padding:0;overflow:hidden;min-height:420px">
            <div class="map-header">
              <span class="section-title" style="font-size:13px">📡 Live Monitoring Map</span>
              <span style="font-size:11px;color:var(--text-muted)">{{ data.areas.length }} areas</span>
            </div>
            <div #mapContainer id="dashboard-map" style="height:380px;width:100%"></div>
          </div>

          <!-- Active Alerts -->
          <div class="card" style="padding:0;overflow:hidden">
            <div class="map-header">
              <span class="section-title" style="font-size:13px">🚨 Active Alerts</span>
              <a routerLink="/alerts" style="font-size:11px;color:var(--green);text-decoration:none">View all →</a>
            </div>
            <div class="alerts-feed">
              <div *ngIf="data.active_alerts.length === 0" class="empty-state" style="padding:40px">
                <div class="empty-state-icon">✅</div>
                <div class="empty-state-title">All clear</div>
                <div class="empty-state-sub">No active alerts</div>
              </div>
              <div class="alert-item" *ngFor="let alert of data.active_alerts"
                   [class.critical]="alert.severity === 'critical'"
                   [class.warning]="alert.severity === 'warning'"
                   routerLink="/alerts">
                <div class="alert-item-header">
                  <span class="badge" [class]="'badge-' + alert.severity">{{ alert.severity }}</span>
                  <span class="alert-time">{{ alert.created_at | date:'MMM d, HH:mm' }}</span>
                </div>
                <div class="alert-item-title">{{ alert.title }}</div>
                <div class="alert-item-meta" *ngIf="alert.change_ha">
                  {{ alert.change_ha | number:'1.1-1' }} ha · {{ alert.change_type }}
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- Trend chart + Areas list -->
        <div style="display:grid;grid-template-columns:1fr 1fr;gap:20px">

          <!-- Forest Cover Trend -->
          <div class="card">
            <div class="section-header">
              <span class="section-title">Forest Cover Trend</span>
              <span style="font-size:11px;color:var(--text-muted)">Last 30 days</span>
            </div>
            <canvas #trendChart id="trend-chart" style="max-height:200px"></canvas>
            <div *ngIf="!data.trend?.length" class="empty-state" style="padding:30px">
              <div class="empty-state-sub">No trend data yet — analyses will populate this chart</div>
            </div>
          </div>

          <!-- Areas Summary -->
          <div class="card">
            <div class="section-header">
              <span class="section-title">Monitored Areas</span>
              <a routerLink="/areas" class="btn btn-outline btn-sm">Manage →</a>
            </div>
            <div class="areas-list">
              <div class="area-row" *ngFor="let area of data.areas.slice(0, 6)">
                <div class="area-color-dot" [style.background]="area.color"></div>
                <div class="area-info">
                  <div class="area-name">{{ area.name }}</div>
                  <div class="area-meta">{{ area.area_ha | number:'1.0-0' }} ha</div>
                </div>
                <div class="area-right">
                  <div class="area-cover" *ngIf="area.forest_cover_pct">
                    {{ area.forest_cover_pct | number:'1.0-1' }}% forest
                  </div>
                  <span class="badge" [class]="'badge-' + (area.risk_level || 'low')" *ngIf="area.risk_level">
                    {{ area.risk_level }}
                  </span>
                </div>
              </div>
              <div *ngIf="data.areas.length === 0" class="empty-state" style="padding:30px">
                <div class="empty-state-icon">📍</div>
                <div class="empty-state-title">No areas yet</div>
                <a routerLink="/areas" class="btn btn-primary btn-sm" style="margin-top:12px">Add your first area</a>
              </div>
            </div>
          </div>

        </div>
      </ng-container>
    </div>
  `,
  styles: [`
    .map-header { display:flex; align-items:center; justify-content:space-between; padding:14px 16px; border-bottom:1px solid var(--border); }
    .alerts-feed { max-height:380px; overflow-y:auto; }
    .alert-item { padding:14px 16px; border-bottom:1px solid rgba(74,222,128,0.04); cursor:pointer; transition:background 0.15s; }
    .alert-item:hover { background:rgba(74,222,128,0.03); }
    .alert-item.critical { border-left:2px solid var(--red); }
    .alert-item.warning  { border-left:2px solid var(--orange); }
    .alert-item-header { display:flex; align-items:center; justify-content:space-between; margin-bottom:6px; }
    .alert-time { font-size:10px; color:var(--text-muted); font-family:monospace; }
    .alert-item-title { font-size:13px; font-weight:500; color:var(--text); margin-bottom:4px; }
    .alert-item-meta { font-size:11px; color:var(--text-muted); }
    .areas-list { display:flex; flex-direction:column; gap:2px; }
    .area-row { display:flex; align-items:center; gap:12px; padding:10px 0; border-bottom:1px solid rgba(74,222,128,0.04); }
    .area-row:last-child { border-bottom:none; }
    .area-color-dot { width:10px; height:10px; border-radius:50%; flex-shrink:0; }
    .area-info { flex:1; min-width:0; }
    .area-name { font-size:13px; font-weight:500; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
    .area-meta { font-size:11px; color:var(--text-muted); }
    .area-right { display:flex; flex-direction:column; align-items:flex-end; gap:4px; }
    .area-cover { font-size:11px; color:var(--green); font-family:monospace; }
  `],
})
export class DashboardComponent implements OnInit, AfterViewInit, OnDestroy {
  @ViewChild('mapContainer') mapContainer!: ElementRef;
  @ViewChild('trendChart') trendChartRef!: ElementRef;

  data: DashboardData | null = null;
  loading    = true;
  lastUpdated = '';
  private map: any;
  private chart: any;

  constructor(private api: ApiService) {}

  ngOnInit() {
    this.load();
  }

  ngAfterViewInit() {
    // Map initialized after data loads
  }

  ngOnDestroy() {
    if (this.map) this.map.remove();
    if (this.chart) this.chart.destroy();
  }

  load() {
    this.loading = true;
    this.api.getDashboard().subscribe({
      next: (data) => {
        this.data = data;
        this.loading = false;
        this.lastUpdated = new Date().toLocaleTimeString();
        setTimeout(() => {
          this.initMap();
          this.initTrendChart();
        }, 100);
      },
      error: () => { this.loading = false; },
    });
  }

  private initMap() {
    if (!this.mapContainer || !this.data) return;
    if (this.map) { this.map.remove(); this.map = null; }

    const el = this.mapContainer.nativeElement;
    this.map = L.map(el, { zoomControl: true, attributionControl: false });

    L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
      attribution: '© OpenStreetMap', maxZoom: 19,
    }).addTo(this.map);

    if (!this.data.areas.length) {
      this.map.setView([0, 0], 2);
      return;
    }

    const bounds: number[][] = [];
    this.data.areas.forEach(area => {
      if (!area.center_lat || !area.center_lon) return;
      const color = this.riskColor(area.risk_level);
      const marker = L.circleMarker([area.center_lat, area.center_lon], {
        radius: Math.max(8, Math.min(20, Math.sqrt(area.area_ha || 100) / 30)),
        fillColor: color, color: color, weight: 2,
        opacity: 0.9, fillOpacity: 0.25,
      }).addTo(this.map);

      marker.bindPopup(`
        <div style="font-family:system-ui;min-width:180px">
          <strong style="color:#e8f0ea">${area.name}</strong><br>
          <span style="color:#a8bfac;font-size:12px">${(area.area_ha || 0).toLocaleString()} ha</span><br>
          ${area.forest_cover_pct ? `<span style="color:#4ade80">${area.forest_cover_pct.toFixed(1)}% forest</span><br>` : ''}
          ${area.risk_level ? `<span style="color:${color}">Risk: ${area.risk_level}</span>` : ''}
        </div>
      `, { className: 'dark-popup' });
      bounds.push([area.center_lat, area.center_lon]);
    });

    if (bounds.length) {
      this.map.fitBounds(bounds as any, { padding: [40, 40], maxZoom: 8 });
    }
  }

  private initTrendChart() {
    if (!this.trendChartRef || !this.data?.trend?.length) return;
    if (this.chart) this.chart.destroy();

    const ctx = this.trendChartRef.nativeElement.getContext('2d');
    this.chart = new Chart(ctx, {
      type: 'line',
      data: {
        labels: this.data.trend.map(p => new Date(p.date).toLocaleDateString('en', { month:'short', day:'numeric' })),
        datasets: [{
          label: 'Forest Cover %',
          data: this.data.trend.map(p => p.value),
          borderColor: '#4ade80', backgroundColor: 'rgba(74,222,128,0.08)',
          borderWidth: 2, fill: true, tension: 0.4,
          pointBackgroundColor: '#4ade80', pointRadius: 3,
        }],
      },
      options: {
        responsive: true, maintainAspectRatio: false,
        plugins: { legend: { display: false } },
        scales: {
          x: { grid: { color: 'rgba(74,222,128,0.05)' }, ticks: { color: '#5a7060', font: { size: 10 } } },
          y: { grid: { color: 'rgba(74,222,128,0.05)' }, ticks: { color: '#5a7060', font: { size: 10 } }, min: 0, max: 100 },
        },
      },
    });
  }

  private riskColor(risk?: string): string {
    return { critical: '#ef4444', high: '#f97316', medium: '#fbbf24', low: '#4ade80' }[risk || 'low'] || '#4ade80';
  }
}
