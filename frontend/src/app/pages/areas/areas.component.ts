// CanopyAI — Areas Page (list + create with map drawing)
import { Component, OnInit, OnDestroy, AfterViewInit, ElementRef, ViewChild } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { ApiService } from '../../services/api.service';
import { AreaOfInterest } from '../../models/models';

declare const L: any;

@Component({
  selector: 'app-areas',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  template: `
    <div class="page">
      <div class="page-header" style="display:flex;align-items:center;justify-content:space-between">
        <div>
          <h1 class="page-title">Areas of Interest</h1>
          <p class="page-sub">Define, monitor and manage geographic areas for forest surveillance</p>
        </div>
        <button class="btn btn-primary" (click)="showCreateModal = true">+ New Area</button>
      </div>

      <!-- Loading -->
      <div class="loading-center" *ngIf="loading"><div class="spinner"></div></div>

      <!-- Areas grid -->
      <div *ngIf="!loading">
        <div *ngIf="areas.length === 0" class="card">
          <div class="empty-state">
            <div class="empty-state-icon">🌲</div>
            <div class="empty-state-title">No areas yet</div>
            <div class="empty-state-sub">Draw your first monitoring zone on the map to begin.</div>
            <button class="btn btn-primary" style="margin-top:20px" (click)="showCreateModal = true">+ Draw First Area</button>
          </div>
        </div>

        <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(320px,1fr));gap:16px" *ngIf="areas.length > 0">
          <div class="card card-hover area-card" *ngFor="let area of areas" [routerLink]="['/areas', area.id]">
            <div style="display:flex;align-items:flex-start;justify-content:space-between;margin-bottom:12px">
              <div style="display:flex;align-items:center;gap:10px">
                <div class="area-dot" [style.background]="area.color"></div>
                <div>
                  <div style="font-weight:600;font-size:15px">{{ area.name }}</div>
                  <div style="font-size:11px;color:var(--text-muted);margin-top:2px">
                    {{ area.area_ha | number:'1.0-0' }} ha
                    <span *ngIf="area.country"> · {{ area.country }}</span>
                  </div>
                </div>
              </div>
              <div style="display:flex;gap:6px;align-items:center">
                <span class="badge" [class]="'badge-' + (area.current_risk_level || 'low')" *ngIf="area.current_risk_level">
                  {{ area.current_risk_level }}
                </span>
                <div class="monitoring-dot" [class.active]="area.monitoring_active" title="{{ area.monitoring_active ? 'Active' : 'Paused' }}"></div>
              </div>
            </div>

            <div class="area-stats">
              <div class="area-stat">
                <span class="area-stat-label">Forest Cover</span>
                <span class="area-stat-value green">
                  {{ area.current_forest_cover_pct != null ? (area.current_forest_cover_pct | number:'1.0-1') + '%' : '—' }}
                </span>
              </div>
              <div class="area-stat">
                <span class="area-stat-label">Frequency</span>
                <span class="area-stat-value">Every {{ area.analysis_frequency_days }}d</span>
              </div>
              <div class="area-stat">
                <span class="area-stat-label">Last Scan</span>
                <span class="area-stat-value">{{ area.last_analysis_at ? (area.last_analysis_at | date:'MMM d') : 'Never' }}</span>
              </div>
            </div>

            <div style="display:flex;gap:8px;margin-top:14px">
              <button class="btn btn-outline btn-sm" (click)="triggerAnalysis(area, $event)">
                {{ analyzing === area.id ? '⏳ Queued' : '🛰 Analyze' }}
              </button>
              <button class="btn btn-outline btn-sm" style="margin-left:auto;color:var(--red);border-color:rgba(239,68,68,0.2)"
                      (click)="confirmDelete(area, $event)">Delete</button>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- ═══ CREATE AREA MODAL ═══ -->
    <div class="modal-backdrop" *ngIf="showCreateModal" (click)="closeModal($event)">
      <div class="modal" (click)="$event.stopPropagation()">
        <div class="modal-header">
          <h2>Create Monitoring Area</h2>
          <button class="modal-close" (click)="showCreateModal = false">×</button>
        </div>

        <div class="modal-body">
          <div class="alert-banner error" *ngIf="createError">{{ createError }}</div>
          <div class="alert-banner success" *ngIf="createSuccess">{{ createSuccess }}</div>

          <div class="form-group">
            <label class="form-label">Area Name *</label>
            <input class="form-control" [(ngModel)]="newArea.name" placeholder="e.g. Amazon Basin Zone A">
          </div>
          <div class="form-group">
            <label class="form-label">Description</label>
            <textarea class="form-control" [(ngModel)]="newArea.description" rows="2"
                      placeholder="What are you monitoring here?"></textarea>
          </div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:14px">
            <div class="form-group">
              <label class="form-label">Alert Threshold (ha)</label>
              <input class="form-control" type="number" [(ngModel)]="newArea.change_threshold_ha" min="0.1" placeholder="5.0">
              <div class="form-hint">Minimum forest loss to trigger alert</div>
            </div>
            <div class="form-group">
              <label class="form-label">Scan Frequency</label>
              <select class="form-control" [(ngModel)]="newArea.analysis_frequency_days">
                <option value="5">Every 5 days (Sentinel-2)</option>
                <option value="7">Weekly</option>
                <option value="14">Bi-weekly</option>
                <option value="30">Monthly</option>
              </select>
            </div>
          </div>

          <div class="form-group">
            <label class="form-label">Draw Area on Map *</label>
            <div class="form-hint" style="margin-bottom:8px">Use the polygon tool (🔷) to draw your monitoring zone</div>
            <div #createMap id="create-map" style="height:300px;border-radius:8px;border:1px solid var(--border)"></div>
            <div class="drawn-info" *ngIf="drawnGeojson">
              ✅ Area drawn: ~{{ drawnAreaHa | number:'1.0-0' }} ha
            </div>
          </div>
        </div>

        <div class="modal-footer">
          <button class="btn btn-outline" (click)="showCreateModal = false">Cancel</button>
          <button class="btn btn-primary" (click)="createArea()" [disabled]="creating || !drawnGeojson || !newArea.name">
            <span *ngIf="!creating">Create Area</span>
            <span *ngIf="creating" class="spinner" style="width:16px;height:16px;border-width:2px;border-top-color:#060c08"></span>
          </button>
        </div>
      </div>
    </div>

    <!-- Delete confirm -->
    <div class="modal-backdrop" *ngIf="deleteTarget" (click)="deleteTarget = null">
      <div class="modal modal-sm" (click)="$event.stopPropagation()">
        <div class="modal-header">
          <h2>Delete Area</h2>
          <button class="modal-close" (click)="deleteTarget = null">×</button>
        </div>
        <div class="modal-body">
          <p>Delete <strong>{{ deleteTarget?.name }}</strong>? This will also remove all analyses and alerts for this area. This cannot be undone.</p>
        </div>
        <div class="modal-footer">
          <button class="btn btn-outline" (click)="deleteTarget = null">Cancel</button>
          <button class="btn btn-danger" (click)="deleteArea()">Delete permanently</button>
        </div>
      </div>
    </div>
  `,
  styles: [`
    .area-card { cursor:pointer; }
    .area-dot { width:12px;height:12px;border-radius:50%;flex-shrink:0;margin-top:2px; }
    .monitoring-dot { width:8px;height:8px;border-radius:50%;background:var(--text-muted);flex-shrink:0; }
    .monitoring-dot.active { background:var(--green);box-shadow:0 0 6px rgba(74,222,128,0.5);animation:pulse 2s infinite; }
    .area-stats { display:grid;grid-template-columns:repeat(3,1fr);gap:8px;background:rgba(74,222,128,0.03);border-radius:8px;padding:12px;border:1px solid var(--border); }
    .area-stat { display:flex;flex-direction:column;gap:3px;text-align:center; }
    .area-stat-label { font-size:9px;letter-spacing:0.06em;text-transform:uppercase;color:var(--text-muted);font-family:monospace; }
    .area-stat-value { font-size:13px;font-weight:600; }
    .modal-backdrop { position:fixed;inset:0;background:rgba(0,0,0,0.7);z-index:100;display:flex;align-items:center;justify-content:center;padding:20px; }
    .modal { background:var(--bg-raised);border:1px solid var(--border-mid);border-radius:16px;width:620px;max-width:100%;max-height:90vh;overflow-y:auto; }
    .modal-sm { width:400px; }
    .modal-header { display:flex;align-items:center;justify-content:space-between;padding:20px 24px;border-bottom:1px solid var(--border); }
    .modal-header h2 { font-size:18px;font-weight:700; }
    .modal-close { background:none;border:none;color:var(--text-muted);font-size:22px;cursor:pointer;line-height:1; }
    .modal-close:hover { color:var(--text); }
    .modal-body { padding:24px; }
    .modal-footer { display:flex;gap:10px;justify-content:flex-end;padding:16px 24px;border-top:1px solid var(--border); }
    .drawn-info { margin-top:8px;font-size:12px;color:var(--green);font-family:monospace; }
    @keyframes pulse { 0%,100%{box-shadow:0 0 0 0 rgba(74,222,128,0.4)} 50%{box-shadow:0 0 0 6px rgba(74,222,128,0)} }
  `],
})
export class AreasComponent implements OnInit, OnDestroy {
  @ViewChild('createMap') createMapRef!: ElementRef;

  areas: AreaOfInterest[] = [];
  loading = true;
  showCreateModal = false;
  analyzing: number | null = null;
  deleteTarget: AreaOfInterest | null = null;
  createError = '';
  createSuccess = '';
  creating = false;
  drawnGeojson: any = null;
  drawnAreaHa = 0;

  newArea = {
    name: '', description: '',
    change_threshold_ha: 5,
    analysis_frequency_days: 5,
  };

  private createMap: any;
  private drawLayer: any;

  constructor(private api: ApiService) {}

  ngOnInit() { this.loadAreas(); }

  ngOnDestroy() { if (this.createMap) this.createMap.remove(); }

  loadAreas() {
    this.api.getAreas().subscribe({
      next: (areas) => { this.areas = areas; this.loading = false; },
      error: () => { this.loading = false; },
    });
  }

  triggerAnalysis(area: AreaOfInterest, e: Event) {
    e.stopPropagation();
    e.preventDefault();
    this.analyzing = area.id;
    this.api.triggerAnalysis(area.id).subscribe({
      next: () => setTimeout(() => this.analyzing = null, 3000),
      error: () => this.analyzing = null,
    });
  }

  confirmDelete(area: AreaOfInterest, e: Event) {
    e.stopPropagation();
    e.preventDefault();
    this.deleteTarget = area;
  }

  deleteArea() {
    if (!this.deleteTarget) return;
    this.api.deleteArea(this.deleteTarget.id).subscribe({
      next: () => {
        this.areas = this.areas.filter(a => a.id !== this.deleteTarget!.id);
        this.deleteTarget = null;
      },
    });
  }

  closeModal(e: Event) {
    this.showCreateModal = false;
    this.resetForm();
  }

  createArea() {
    if (!this.drawnGeojson || !this.newArea.name) return;
    this.creating = true;
    this.createError = '';

    this.api.createArea({
      name:                    this.newArea.name,
      description:             this.newArea.description,
      geometry_geojson:        this.drawnGeojson,
      change_threshold_ha:     this.newArea.change_threshold_ha,
      analysis_frequency_days: this.newArea.analysis_frequency_days,
      monitoring_active:       true,
    }).subscribe({
      next: (area) => {
        this.areas.unshift(area);
        this.creating = false;
        this.showCreateModal = false;
        this.resetForm();
      },
      error: (e: Error) => {
        this.createError = e.message;
        this.creating = false;
      },
    });
  }

  private resetForm() {
    this.newArea = { name: '', description: '', change_threshold_ha: 5, analysis_frequency_days: 5 };
    this.drawnGeojson = null;
    this.drawnAreaHa = 0;
    this.createError = '';
    this.createSuccess = '';
    if (this.createMap) { this.createMap.remove(); this.createMap = null; }
  }

  // Initialize draw map when modal opens
  ngAfterViewInit() {}

  // Watch for modal open
  ngDoCheck() {
    if (this.showCreateModal && !this.createMap && this.createMapRef) {
      setTimeout(() => this.initDrawMap(), 50);
    }
  }

  private initDrawMap() {
    if (!this.createMapRef || this.createMap) return;
    const el = this.createMapRef.nativeElement;
    this.createMap = L.map(el).setView([0, 20], 3);

    L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_nolabels/{z}/{x}/{y}{r}.png').addTo(this.createMap);

    this.drawLayer = new L.FeatureGroup();
    this.createMap.addLayer(this.drawLayer);

    const drawControl = new L.Control.Draw({
      draw: { polygon: { shapeOptions: { color: '#4ade80', fillColor: '#4ade80', fillOpacity: 0.15 } }, rectangle: false, circle: false, circlemarker: false, marker: false, polyline: false },
      edit: { featureGroup: this.drawLayer },
    });
    this.createMap.addControl(drawControl);

    this.createMap.on(L.Draw.Event.CREATED, (e: any) => {
      this.drawLayer.clearLayers();
      this.drawLayer.addLayer(e.layer);
      this.drawnGeojson = e.layer.toGeoJSON().geometry;
      this.drawnAreaHa = this.estimateAreaHa(this.drawnGeojson);
    });
  }

  private estimateAreaHa(geojson: any): number {
    const coords = geojson.coordinates[0];
    // Shoelace formula in degrees → approximate ha near equator
    let area = 0;
    for (let i = 0; i < coords.length - 1; i++) {
      area += coords[i][0] * coords[i+1][1] - coords[i+1][0] * coords[i][1];
    }
    return Math.abs(area / 2) * 111320 * 111320 / 10000;
  }
}
