// CanopyAI — Settings Page
import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { ApiService } from '../../services/api.service';
import { User, Organization, NotificationConfig } from '../../models/models';

@Component({
  selector: 'app-settings',
  standalone: true,
  imports: [CommonModule, FormsModule],
  template: `
    <div class="page">
      <div class="page-header">
        <h1 class="page-title">Settings</h1>
        <p class="page-sub">Manage your profile, organization, notifications and API access</p>
      </div>

      <!-- Tab nav -->
      <div class="settings-tabs">
        <button *ngFor="let tab of tabs" class="tab-btn" [class.active]="activeTab === tab.id" (click)="activeTab = tab.id">
          {{ tab.label }}
        </button>
      </div>

      <!-- ═══ PROFILE TAB ═══ -->
      <div class="tab-content" *ngIf="activeTab === 'profile' && user">
        <div class="card" style="max-width:560px">
          <h2 class="settings-section-title">Personal Profile</h2>
          <div class="alert-banner success" *ngIf="profileSuccess">{{ profileSuccess }}</div>
          <div class="alert-banner error"   *ngIf="profileError">{{ profileError }}</div>
          <div class="form-group"><label class="form-label">Full Name</label>
            <input class="form-control" [(ngModel)]="profileForm.full_name"></div>
          <div class="form-group"><label class="form-label">Email</label>
            <input class="form-control" [value]="user.email" disabled style="opacity:0.5"></div>
          <div class="form-group"><label class="form-label">Phone (for SMS alerts)</label>
            <input class="form-control" [(ngModel)]="profileForm.phone" placeholder="+1 234 567 8900"></div>
          <div class="form-group"><label class="form-label">Timezone</label>
            <select class="form-control" [(ngModel)]="profileForm.timezone">
              <option *ngFor="let tz of timezones" [value]="tz">{{ tz }}</option>
            </select>
          </div>
          <div class="settings-row">
            <div class="settings-row-label">
              <strong>Email Notifications</strong>
              <span>Receive alert emails for your monitored areas</span>
            </div>
            <label class="toggle">
              <input type="checkbox" [(ngModel)]="profileForm.notify_email">
              <span class="toggle-slider"></span>
            </label>
          </div>
          <div class="settings-row">
            <div class="settings-row-label">
              <strong>SMS Notifications</strong>
              <span>Critical alerts via SMS to your phone</span>
            </div>
            <label class="toggle">
              <input type="checkbox" [(ngModel)]="profileForm.notify_sms">
              <span class="toggle-slider"></span>
            </label>
          </div>
          <button class="btn btn-primary" style="margin-top:8px" (click)="saveProfile()" [disabled]="savingProfile">
            {{ savingProfile ? 'Saving...' : 'Save Profile' }}
          </button>
        </div>

        <div class="card" style="max-width:560px;margin-top:20px">
          <h2 class="settings-section-title">Change Password</h2>
          <div class="alert-banner success" *ngIf="pwSuccess">{{ pwSuccess }}</div>
          <div class="alert-banner error"   *ngIf="pwError">{{ pwError }}</div>
          <div class="form-group"><label class="form-label">Current Password</label>
            <input class="form-control" type="password" [(ngModel)]="pwForm.current"></div>
          <div class="form-group"><label class="form-label">New Password</label>
            <input class="form-control" type="password" [(ngModel)]="pwForm.new"></div>
          <button class="btn btn-outline" (click)="changePassword()" [disabled]="savingPw">
            {{ savingPw ? 'Updating...' : 'Change Password' }}
          </button>
        </div>
      </div>

      <!-- ═══ ORGANIZATION TAB ═══ -->
      <div class="tab-content" *ngIf="activeTab === 'organization' && org">
        <div class="card" style="max-width:560px">
          <h2 class="settings-section-title">Organization Details</h2>
          <div class="alert-banner success" *ngIf="orgSuccess">{{ orgSuccess }}</div>
          <div class="form-group"><label class="form-label">Organization Name</label>
            <input class="form-control" [(ngModel)]="orgForm.name"></div>
          <div class="form-group"><label class="form-label">Description</label>
            <textarea class="form-control" [(ngModel)]="orgForm.description" rows="3"></textarea></div>
          <div class="form-group"><label class="form-label">Website</label>
            <input class="form-control" [(ngModel)]="orgForm.website" placeholder="https://..."></div>
          <div class="form-group"><label class="form-label">Brand Color</label>
            <div style="display:flex;gap:8px;align-items:center">
              <input type="color" [(ngModel)]="orgForm.brand_primary_color" style="width:40px;height:36px;border-radius:6px;border:1px solid var(--border);background:none;cursor:pointer;padding:2px">
              <input class="form-control" [(ngModel)]="orgForm.brand_primary_color" placeholder="#4ade80" style="flex:1">
            </div>
          </div>
          <button class="btn btn-primary" (click)="saveOrg()" [disabled]="savingOrg">
            {{ savingOrg ? 'Saving...' : 'Save Organization' }}
          </button>
        </div>
      </div>

      <!-- ═══ NOTIFICATIONS TAB ═══ -->
      <div class="tab-content" *ngIf="activeTab === 'notifications'">
        <div class="card" style="max-width:700px">
          <div class="section-header" style="margin-bottom:16px">
            <h2 class="settings-section-title" style="margin:0">Alert Channels</h2>
            <button class="btn btn-primary btn-sm" (click)="showAddChannel = true">+ Add Channel</button>
          </div>
          <p style="font-size:13px;color:var(--text-muted);margin-bottom:20px">
            Configure where alerts are delivered. Each channel can filter by severity level.
          </p>

          <div *ngIf="notifConfigs.length === 0" class="empty-state" style="padding:30px">
            <div class="empty-state-icon">🔔</div>
            <div class="empty-state-title">No channels configured</div>
            <div class="empty-state-sub">Add an email, SMS, Slack or webhook channel to receive alerts</div>
          </div>

          <div class="notif-list" *ngIf="notifConfigs.length > 0">
            <div class="notif-item" *ngFor="let config of notifConfigs">
              <div class="notif-icon">{{ channelIcon(config.channel) }}</div>
              <div class="notif-info">
                <div class="notif-channel">{{ config.channel }}</div>
                <div class="notif-detail" *ngIf="config.email_addresses?.length">
                  {{ config.email_addresses?.join(', ') }}
                </div>
                <div class="notif-detail" *ngIf="config.phone_numbers?.length">
                  {{ config.phone_numbers?.join(', ') }}
                </div>
                <div class="notif-severities">
                  <span class="badge" [class]="'badge-' + s" *ngFor="let s of config.alert_severities">{{ s }}</span>
                </div>
              </div>
              <button class="btn btn-danger btn-sm" (click)="deleteNotifConfig(config.id)">Remove</button>
            </div>
          </div>
        </div>
      </div>

      <!-- ═══ API TAB ═══ -->
      <div class="tab-content" *ngIf="activeTab === 'api' && org">
        <div class="card" style="max-width:600px">
          <h2 class="settings-section-title">API Access</h2>
          <p style="font-size:13px;color:var(--text-dim);margin-bottom:20px;line-height:1.6">
            Use the CanopyAI API to integrate forest monitoring into your own systems.
            Available on Professional and Enterprise plans.
          </p>
          <div *ngIf="!org.api_key_set" class="info-box" style="margin-bottom:20px">
            Your plan does not include API access. Upgrade to Professional to enable API integration.
          </div>
          <div *ngIf="org.api_key_set">
            <div class="form-group">
              <label class="form-label">API Key</label>
              <div style="display:flex;gap:8px">
                <input class="form-control mono" [value]="revealedApiKey || '••••••••••••••••••••••••••••••••'" readonly style="flex:1">
                <button class="btn btn-outline btn-sm" (click)="revealApiKey()">{{ revealedApiKey ? 'Hide' : 'Show' }}</button>
              </div>
            </div>
            <div class="form-group">
              <label class="form-label">Base URL</label>
              <input class="form-control mono" value="https://api.canopyai.io/v1" readonly>
            </div>
          </div>
          <div style="display:flex;gap:8px;margin-top:8px">
            <button class="btn btn-outline" (click)="regenerateApiKey()" *ngIf="org.api_key_set">
              🔄 Regenerate Key
            </button>
          </div>
          <div class="code-example">
            <div class="code-label">Example request</div>
            <pre>curl https://api.canopyai.io/v1/areas \\
  -H "X-API-Key: YOUR_KEY" \\
  -H "Content-Type: application/json"</pre>
          </div>
        </div>
      </div>
    </div>

    <!-- Add Channel Modal -->
    <div class="modal-backdrop" *ngIf="showAddChannel" (click)="showAddChannel = false">
      <div class="modal" (click)="$event.stopPropagation()">
        <div class="modal-header">
          <h2>Add Alert Channel</h2>
          <button class="modal-close" (click)="showAddChannel = false">×</button>
        </div>
        <div class="modal-body">
          <div class="form-group"><label class="form-label">Channel Type</label>
            <select class="form-control" [(ngModel)]="channelForm.channel">
              <option value="email">Email</option>
              <option value="sms">SMS</option>
              <option value="slack">Slack Webhook</option>
              <option value="webhook">Custom Webhook</option>
            </select>
          </div>
          <div class="form-group" *ngIf="channelForm.channel === 'email'">
            <label class="form-label">Email Addresses (comma-separated)</label>
            <input class="form-control" [(ngModel)]="channelForm.emailStr" placeholder="alerts@org.com, team@org.com">
          </div>
          <div class="form-group" *ngIf="channelForm.channel === 'sms'">
            <label class="form-label">Phone Numbers (comma-separated, with country code)</label>
            <input class="form-control" [(ngModel)]="channelForm.phoneStr" placeholder="+1234567890, +0987654321">
          </div>
          <div class="form-group" *ngIf="channelForm.channel === 'slack'">
            <label class="form-label">Slack Webhook URL</label>
            <input class="form-control" [(ngModel)]="channelForm.slack_webhook_url" placeholder="https://hooks.slack.com/services/...">
          </div>
          <div class="form-group" *ngIf="channelForm.channel === 'webhook'">
            <label class="form-label">Webhook URL</label>
            <input class="form-control" [(ngModel)]="channelForm.webhook_url" placeholder="https://your-server.com/webhooks/canopyai">
          </div>
          <div class="form-group">
            <label class="form-label">Notify on Severities</label>
            <div style="display:flex;gap:8px;flex-wrap:wrap">
              <label class="checkbox-pill" *ngFor="let s of ['critical','warning','information']">
                <input type="checkbox" [checked]="channelForm.alert_severities.includes(s)"
                       (change)="toggleSeverity(s)">
                <span>{{ s }}</span>
              </label>
            </div>
          </div>
        </div>
        <div class="modal-footer">
          <button class="btn btn-outline" (click)="showAddChannel = false">Cancel</button>
          <button class="btn btn-primary" (click)="addChannel()">Add Channel</button>
        </div>
      </div>
    </div>
  `,
  styles: [`
    .settings-tabs { display:flex;gap:4px;border-bottom:1px solid var(--border);margin-bottom:24px; }
    .tab-btn { background:none;border:none;padding:10px 18px;font-size:13px;font-weight:500;color:var(--text-muted);cursor:pointer;border-bottom:2px solid transparent;transition:all 0.2s;margin-bottom:-1px; }
    .tab-btn:hover  { color:var(--text); }
    .tab-btn.active { color:var(--green);border-bottom-color:var(--green); }
    .settings-section-title { font-size:16px;font-weight:600;margin-bottom:20px; }
    .settings-row { display:flex;align-items:center;justify-content:space-between;padding:14px 0;border-top:1px solid var(--border); }
    .settings-row-label { display:flex;flex-direction:column;gap:2px; }
    .settings-row-label strong { font-size:14px;font-weight:500; }
    .settings-row-label span { font-size:12px;color:var(--text-muted); }
    .toggle { position:relative;display:inline-block;width:44px;height:24px;flex-shrink:0; }
    .toggle input { opacity:0;width:0;height:0; }
    .toggle-slider { position:absolute;inset:0;background:rgba(255,255,255,0.1);border-radius:12px;cursor:pointer;transition:0.2s; }
    .toggle-slider::before { content:'';position:absolute;width:18px;height:18px;left:3px;bottom:3px;background:white;border-radius:50%;transition:0.2s; }
    .toggle input:checked + .toggle-slider { background:var(--green); }
    .toggle input:checked + .toggle-slider::before { transform:translateX(20px); }
    .notif-list { display:flex;flex-direction:column;gap:8px; }
    .notif-item { display:flex;align-items:center;gap:12px;padding:14px;background:rgba(74,222,128,0.03);border:1px solid var(--border);border-radius:8px; }
    .notif-icon { font-size:20px;flex-shrink:0; }
    .notif-info { flex:1; }
    .notif-channel { font-size:13px;font-weight:600;text-transform:capitalize;margin-bottom:3px; }
    .notif-detail  { font-size:12px;color:var(--text-muted); }
    .notif-severities { display:flex;gap:4px;margin-top:6px; }
    .info-box { background:rgba(74,222,128,0.04);border:1px solid var(--border);border-radius:8px;padding:14px;font-size:13px;color:var(--text-dim);line-height:1.6; }
    .code-example { margin-top:20px;background:var(--bg);border:1px solid var(--border);border-radius:8px;overflow:hidden; }
    .code-label { font-size:10px;letter-spacing:0.08em;text-transform:uppercase;color:var(--text-muted);padding:8px 14px;border-bottom:1px solid var(--border);font-family:monospace; }
    .code-example pre { padding:14px;font-size:12px;color:var(--text-dim);font-family:monospace;white-space:pre-wrap;word-break:break-all; }
    .checkbox-pill { display:flex;align-items:center;gap:6px;padding:6px 12px;border:1px solid var(--border);border-radius:20px;cursor:pointer;font-size:12px;transition:all 0.2s; }
    .checkbox-pill input { cursor:pointer; }
    .checkbox-pill:has(input:checked) { border-color:var(--green);color:var(--green);background:rgba(74,222,128,0.08); }
    .modal-backdrop { position:fixed;inset:0;background:rgba(0,0,0,0.7);z-index:100;display:flex;align-items:center;justify-content:center;padding:20px; }
    .modal { background:var(--bg-raised);border:1px solid var(--border-mid);border-radius:16px;width:520px;max-width:100%;max-height:90vh;overflow-y:auto; }
    .modal-header { display:flex;align-items:center;justify-content:space-between;padding:20px 24px;border-bottom:1px solid var(--border); }
    .modal-header h2 { font-size:18px;font-weight:700; }
    .modal-close { background:none;border:none;color:var(--text-muted);font-size:22px;cursor:pointer; }
    .modal-body { padding:24px; }
    .modal-footer { display:flex;gap:10px;justify-content:flex-end;padding:16px 24px;border-top:1px solid var(--border); }
  `],
})
export class SettingsComponent implements OnInit {
  user: User | null = null;
  org:  Organization | null = null;
  notifConfigs: NotificationConfig[] = [];

  activeTab = 'profile';
  tabs = [
    { id: 'profile',       label: '👤 Profile' },
    { id: 'organization',  label: '🏢 Organization' },
    { id: 'notifications', label: '🔔 Notifications' },
    { id: 'api',           label: '🔌 API' },
  ];

  profileForm:  any = {};
  orgForm:      any = {};
  pwForm        = { current: '', new: '' };
  channelForm   = { channel: 'email', emailStr: '', phoneStr: '', slack_webhook_url: '', webhook_url: '', alert_severities: ['critical', 'warning'] };

  savingProfile = false; profileSuccess = ''; profileError = '';
  savingOrg     = false; orgSuccess     = '';
  savingPw      = false; pwSuccess      = ''; pwError      = '';
  showAddChannel = false;
  revealedApiKey = '';

  timezones = ['UTC', 'America/New_York', 'America/Chicago', 'America/Los_Angeles',
               'Europe/London', 'Europe/Paris', 'Africa/Accra', 'Africa/Lagos',
               'Asia/Singapore', 'Asia/Tokyo', 'Australia/Sydney'];

  constructor(private api: ApiService) {}

  ngOnInit() {
    this.api.getMe().subscribe(u => {
      this.user = u;
      this.profileForm = { full_name: u.full_name, phone: u.phone || '', timezone: u.timezone, notify_email: u.notify_email, notify_sms: u.notify_sms };
    });
    this.api.getMyOrg().subscribe(o => {
      this.org = o;
      this.orgForm = { name: o.name, description: o.description || '', website: (o as any).website || '', brand_primary_color: o.brand_primary_color };
    });
    this.api.getNotificationConfigs().subscribe(c => this.notifConfigs = c);
  }

  saveProfile() {
    this.savingProfile = true; this.profileSuccess = ''; this.profileError = '';
    this.api.updateProfile(this.profileForm).subscribe({
      next: () => { this.profileSuccess = 'Profile saved.'; this.savingProfile = false; },
      error: (e: Error) => { this.profileError = e.message; this.savingProfile = false; },
    });
  }

  changePassword() {
    this.savingPw = true; this.pwSuccess = ''; this.pwError = '';
    this.api.changePassword(this.pwForm.current, this.pwForm.new).subscribe({
      next: () => { this.pwSuccess = 'Password updated.'; this.savingPw = false; this.pwForm = { current:'', new:'' }; },
      error: (e: Error) => { this.pwError = e.message; this.savingPw = false; },
    });
  }

  saveOrg() {
    this.savingOrg = true;
    this.api.updateMyOrg(this.orgForm).subscribe({
      next: () => { this.orgSuccess = 'Organization saved.'; this.savingOrg = false; },
      error: () => { this.savingOrg = false; },
    });
  }

  deleteNotifConfig(id: number) {
    this.api.deleteNotificationConfig(id).subscribe({
      next: () => { this.notifConfigs = this.notifConfigs.filter(c => c.id !== id); },
    });
  }

  addChannel() {
    const data: any = {
      channel: this.channelForm.channel,
      alert_severities: this.channelForm.alert_severities,
    };
    if (this.channelForm.channel === 'email')   data.email_addresses   = this.channelForm.emailStr.split(',').map(s => s.trim()).filter(Boolean);
    if (this.channelForm.channel === 'sms')     data.phone_numbers     = this.channelForm.phoneStr.split(',').map(s => s.trim()).filter(Boolean);
    if (this.channelForm.channel === 'slack')   data.slack_webhook_url = this.channelForm.slack_webhook_url;
    if (this.channelForm.channel === 'webhook') data.webhook_url       = this.channelForm.webhook_url;

    this.api.createNotificationConfig(data).subscribe({
      next: (c) => { this.notifConfigs.push(c); this.showAddChannel = false; },
    });
  }

  toggleSeverity(s: string) {
    const idx = this.channelForm.alert_severities.indexOf(s);
    if (idx >= 0) this.channelForm.alert_severities.splice(idx, 1);
    else this.channelForm.alert_severities.push(s);
  }

  channelIcon(channel: string): string {
    return { email: '📧', sms: '📱', slack: '💬', webhook: '🔗' }[channel] || '🔔';
  }

  revealApiKey() {
    if (this.revealedApiKey) { this.revealedApiKey = ''; return; }
    this.api.regenerateApiKey().subscribe({ next: (r) => this.revealedApiKey = r.api_key });
  }

  regenerateApiKey() {
    if (!confirm('Regenerate API key? The old key will stop working immediately.')) return;
    this.api.regenerateApiKey().subscribe({ next: (r) => { this.revealedApiKey = r.api_key; if (this.org) this.org.api_key_set = true; } });
  }
}
