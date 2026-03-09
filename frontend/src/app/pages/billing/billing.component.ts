// CanopyAI — Billing Page
// Full subscription management, plan comparison, and Stripe portal integration
import { Component, OnInit } from '@angular/core';
import { CommonModule, DecimalPipe } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { ApiService } from '../../services/api.service';
import { BillingStatus, Organization } from '../../models/models';

const PLANS = [
  {
    id: 'starter',
    name: 'Starter',
    price: 299,
    color: '#a8bfac',
    features: [
      '3 monitoring areas',
      'Monthly PDF reports',
      'Email alerts',
      'Sentinel-2 imagery (5-day)',
      'GAT AI analysis',
      '12-month data retention',
    ],
    limit_areas: 3,
  },
  {
    id: 'professional',
    name: 'Professional',
    price: 699,
    color: '#4ade80',
    featured: true,
    features: [
      '10 monitoring areas',
      'Weekly PDF reports',
      'Email + SMS + Slack alerts',
      'REST API access',
      'Carbon MRV reports',
      '24-month data retention',
      'Priority support',
    ],
    limit_areas: 10,
  },
  {
    id: 'enterprise',
    name: 'Enterprise',
    price: 1999,
    color: '#818cf8',
    features: [
      'Unlimited monitoring areas',
      'Daily reports',
      'All alert channels + webhooks',
      'Full API access',
      'White-label reports',
      'Custom integrations',
      'Unlimited data retention',
      'Dedicated support',
      'SLA guarantee',
    ],
    limit_areas: -1,
  },
];

@Component({
  selector: 'app-billing',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink, DecimalPipe],
  template: `
    <div class="page">
      <div class="page-header">
        <div>
          <h1 class="page-title">Billing & Plans</h1>
          <p class="page-sub">Manage your subscription and payment methods</p>
        </div>
      </div>

      <div class="loading-center" *ngIf="loading"><div class="spinner"></div></div>

      <ng-container *ngIf="!loading">
        <!-- Current Plan Banner -->
        <div class="current-plan-banner" *ngIf="billing">
          <div class="current-plan-left">
            <div class="current-plan-label">Current Plan</div>
            <div class="current-plan-name">{{ getPlanName(billing.subscription_plan) }}</div>
            <div class="current-plan-status" [class.active]="billing.subscription_active" [class.inactive]="!billing.subscription_active">
              <span class="status-dot"></span>
              {{ billing.subscription_active ? 'Active' : 'Inactive — Subscribe to activate' }}
            </div>
          </div>
          <div class="current-plan-right">
            <div *ngIf="billing.trial_ends_at" class="trial-notice">
              🌱 Free trial ends {{ billing.trial_ends_at | date:'MMM d, y' }}
            </div>
            <div class="current-plan-actions">
              <button class="btn btn-outline" (click)="openPortal()" *ngIf="billing.subscription_active">
                Manage Billing →
              </button>
              <button class="btn btn-danger btn-sm" (click)="confirmCancel = true" *ngIf="billing.subscription_active">
                Cancel Plan
              </button>
            </div>
          </div>
        </div>

        <!-- Usage Summary -->
        <div class="usage-grid" *ngIf="org">
          <div class="usage-card">
            <div class="usage-label">Monitoring Areas</div>
            <div class="usage-bar-wrap">
              <div class="usage-bar">
                <div class="usage-fill" [style.width.%]="areasUsagePct" [class.over]="areasUsagePct >= 90"></div>
              </div>
              <span class="usage-text">{{ areaCount }} / {{ maxAreas === -1 ? '∞' : maxAreas }}</span>
            </div>
          </div>
          <div class="usage-card">
            <div class="usage-label">Plan</div>
            <div class="usage-value">{{ getPlanName(org.subscription_plan) }}</div>
          </div>
          <div class="usage-card">
            <div class="usage-label">API Access</div>
            <div class="usage-value" [class.green]="hasApiAccess" [class.muted]="!hasApiAccess">
              {{ hasApiAccess ? 'Enabled' : 'Upgrade to enable' }}
            </div>
          </div>
          <div class="usage-card">
            <div class="usage-label">Report Frequency</div>
            <div class="usage-value">{{ reportFrequency }}</div>
          </div>
        </div>

        <!-- Plans Comparison -->
        <div class="section-header" style="margin-top: 32px; margin-bottom: 20px">
          <span class="section-title">Change Plan</span>
          <div class="billing-toggle">
            <span [class.active]="!annual" (click)="annual = false">Monthly</span>
            <span class="toggle-sep">/</span>
            <span [class.active]="annual" (click)="annual = true">Annual <span class="save-badge">Save 20%</span></span>
          </div>
        </div>

        <div class="plans-grid">
          <div class="plan-card"
               *ngFor="let plan of plans"
               [class.featured]="plan.featured"
               [class.current]="isCurrent(plan.id)">
            <div class="plan-badge featured-badge" *ngIf="plan.featured">Most Popular</div>
            <div class="plan-badge current-badge" *ngIf="isCurrent(plan.id) && !plan.featured">Current</div>

            <div class="plan-header">
              <div class="plan-name" [style.color]="plan.color">{{ plan.name }}</div>
              <div class="plan-price">
                <span class="plan-dollar">$</span>
                <span class="plan-amount">{{ annual ? Math.floor(plan.price * 0.8) : plan.price }}</span>
                <span class="plan-period">/mo</span>
              </div>
              <div class="plan-annual-note" *ngIf="annual">
                Billed annually (/year)
              </div>
            </div>

            <ul class="plan-features">
              <li *ngFor="let f of plan.features">
                <span class="check" [style.color]="plan.color">✓</span>
                {{ f }}
              </li>
            </ul>

            <button class="plan-cta"
                    [class.btn-primary]="plan.featured && !isCurrent(plan.id)"
                    [class.btn-outline]="!plan.featured || isCurrent(plan.id)"
                    [class.btn-disabled]="isCurrent(plan.id)"
                    [disabled]="isCurrent(plan.id) || changingPlan"
                    (click)="selectPlan(plan.id)">
              <ng-container *ngIf="!isCurrent(plan.id)">
                {{ billing?.subscription_active ? 'Switch to ' + plan.name : 'Subscribe — ' + plan.name }}
              </ng-container>
              <ng-container *ngIf="isCurrent(plan.id)">Current Plan</ng-container>
            </button>
          </div>
        </div>

        <!-- Enterprise CTA -->
        <div class="enterprise-cta">
          <div class="enterprise-cta-left">
            <h3>Need something custom?</h3>
            <p>Government agencies, large NGOs and carbon fund managers often need custom integrations, data residency, and white-label reporting. Let's talk.</p>
          </div>
          <a href="mailto:enterprise@canopyai.io" class="btn btn-outline">Contact Enterprise Sales →</a>
        </div>

        <!-- Billing History -->
        <div class="section-header" style="margin-top: 32px; margin-bottom: 16px">
          <span class="section-title">Invoice History</span>
          <button class="btn btn-outline btn-sm" (click)="openPortal()">Manage in Stripe →</button>
        </div>

        <div class="card" style="padding: 0; overflow: hidden">
          <div class="empty-state" style="padding: 40px">
            <div class="empty-state-icon">🧾</div>
            <div class="empty-state-title" *ngIf="billing?.subscription_active">Invoices managed in Stripe</div>
            <div class="empty-state-sub" *ngIf="billing?.subscription_active">
              Click "Manage Billing" to view invoices, update payment method, or download receipts.
            </div>
            <div class="empty-state-title" *ngIf="!billing?.subscription_active">No billing history</div>
            <div class="empty-state-sub" *ngIf="!billing?.subscription_active">Subscribe to a plan to start monitoring.</div>
          </div>
        </div>
      </ng-container>
    </div>

    <!-- Subscribe Modal -->
    <div class="modal-backdrop" *ngIf="subscribeModal.open" (click)="subscribeModal.open = false">
      <div class="modal" (click)="$event.stopPropagation()">
        <div class="modal-header">
          <h2>{{ billing?.subscription_active ? 'Change Plan' : 'Subscribe' }}</h2>
          <button class="modal-close" (click)="subscribeModal.open = false">×</button>
        </div>
        <div class="modal-body">
          <div class="alert-banner error" *ngIf="subscribeError">{{ subscribeError }}</div>
          <div class="alert-banner success" *ngIf="subscribeSuccess">{{ subscribeSuccess }}</div>

          <div class="selected-plan-summary">
            <div class="selected-plan-name">{{ getPlanName(subscribeModal.planId) }} Plan</div>
            <div class="selected-plan-price">/month</div>
          </div>

          <div *ngIf="!billing?.subscription_active">
            <p style="font-size: 13px; color: var(--text-dim); margin-bottom: 16px; line-height: 1.6">
              You'll be taken to our secure Stripe checkout to complete payment.
              Your monitoring starts immediately after payment.
            </p>
            <div class="info-box">
              🔒 Payments processed securely by Stripe. CanopyAI never stores card details.
            </div>
          </div>

          <div *ngIf="billing?.subscription_active">
            <p style="font-size: 13px; color: var(--text-dim); margin-bottom: 16px; line-height: 1.6">
              Your plan will be updated immediately. Any difference in price will be prorated on your next invoice.
            </p>
          </div>
        </div>
        <div class="modal-footer">
          <button class="btn btn-outline" (click)="subscribeModal.open = false">Cancel</button>
          <button class="btn btn-primary" (click)="confirmSubscribe()" [disabled]="subscribing">
            <span *ngIf="!subscribing">{{ billing?.subscription_active ? 'Switch Plan' : 'Proceed to Checkout →' }}</span>
            <span *ngIf="subscribing" class="spinner" style="width:16px;height:16px;border-width:2px;border-top-color:#060c08"></span>
          </button>
        </div>
      </div>
    </div>

    <!-- Cancel Confirm -->
    <div class="modal-backdrop" *ngIf="confirmCancel" (click)="confirmCancel = false">
      <div class="modal modal-sm" (click)="$event.stopPropagation()">
        <div class="modal-header">
          <h2 style="color: var(--red)">Cancel Subscription</h2>
          <button class="modal-close" (click)="confirmCancel = false">×</button>
        </div>
        <div class="modal-body">
          <p style="font-size: 14px; color: var(--text-dim); line-height: 1.7">
            Are you sure? Your subscription will remain active until the end of the current billing period.
            After that, monitoring will stop and you won't receive alerts or reports.
          </p>
          <div class="alert-banner warning" style="margin-top: 14px">
            ⚠️ Forest monitoring stops at period end. Alerts and reports will no longer be generated.
          </div>
        </div>
        <div class="modal-footer">
          <button class="btn btn-outline" (click)="confirmCancel = false">Keep Subscription</button>
          <button class="btn btn-danger" (click)="cancelSubscription()">Cancel at Period End</button>
        </div>
      </div>
    </div>
  `,
  styles: [`
    /* Current plan banner */
    .current-plan-banner {
      background: var(--bg-card); border: 1px solid var(--border-mid); border-radius: 12px;
      padding: 24px; display: flex; align-items: center; justify-content: space-between;
      margin-bottom: 20px; flex-wrap: wrap; gap: 16px;
    }
    .current-plan-label { font-size: 10px; text-transform: uppercase; letter-spacing: 0.08em; color: var(--text-muted); font-family: monospace; margin-bottom: 4px; }
    .current-plan-name  { font-size: 24px; font-weight: 700; color: var(--text); }
    .current-plan-status { display: flex; align-items: center; gap: 6px; font-size: 13px; margin-top: 4px; }
    .current-plan-status.active   { color: var(--green); }
    .current-plan-status.inactive { color: var(--text-muted); }
    .status-dot { width: 7px; height: 7px; border-radius: 50%; background: currentColor; }
    .current-plan-right { display: flex; flex-direction: column; align-items: flex-end; gap: 10px; }
    .current-plan-actions { display: flex; gap: 8px; }
    .trial-notice { font-size: 12px; color: var(--orange); background: rgba(249,115,22,0.1); border: 1px solid rgba(249,115,22,0.2); padding: 6px 12px; border-radius: 6px; }

    /* Usage grid */
    .usage-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 14px; margin-bottom: 4px; }
    .usage-card { background: var(--bg-card); border: 1px solid var(--border); border-radius: 10px; padding: 16px; }
    .usage-label { font-size: 10px; text-transform: uppercase; letter-spacing: 0.07em; color: var(--text-muted); font-family: monospace; margin-bottom: 8px; }
    .usage-value { font-size: 15px; font-weight: 600; color: var(--text); }
    .usage-value.green { color: var(--green); }
    .usage-value.muted { color: var(--text-muted); }
    .usage-bar-wrap { display: flex; align-items: center; gap: 10px; }
    .usage-bar { flex: 1; height: 6px; background: rgba(74,222,128,0.1); border-radius: 3px; overflow: hidden; }
    .usage-fill { height: 100%; background: var(--green); border-radius: 3px; transition: width 0.4s; }
    .usage-fill.over { background: var(--orange); }
    .usage-text { font-size: 12px; font-family: monospace; color: var(--text-dim); white-space: nowrap; }

    /* Billing toggle */
    .billing-toggle { display: flex; align-items: center; gap: 8px; font-size: 13px; color: var(--text-muted); }
    .billing-toggle span { cursor: pointer; padding: 4px 8px; border-radius: 6px; transition: all 0.2s; }
    .billing-toggle span.active { color: var(--green); background: rgba(74,222,128,0.1); }
    .toggle-sep { color: var(--border); }
    .save-badge { background: rgba(74,222,128,0.15); color: var(--green); font-size: 10px; padding: 2px 6px; border-radius: 4px; font-weight: 600; margin-left: 4px; }

    /* Plans grid */
    .plans-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 16px; margin-bottom: 24px; }
    .plan-card {
      background: var(--bg-card); border: 1px solid var(--border); border-radius: 16px;
      padding: 28px; display: flex; flex-direction: column; gap: 16px;
      position: relative; transition: border-color 0.2s, box-shadow 0.2s;
    }
    .plan-card:hover { border-color: var(--border-mid); }
    .plan-card.featured { border-color: rgba(74,222,128,0.35); box-shadow: 0 0 32px rgba(74,222,128,0.08); }
    .plan-card.current { border-color: rgba(74,222,128,0.2); }
    .plan-badge { position: absolute; top: -10px; left: 50%; transform: translateX(-50%); white-space: nowrap; font-size: 10px; font-weight: 700; letter-spacing: 0.08em; text-transform: uppercase; padding: 3px 12px; border-radius: 10px; }
    .featured-badge { background: var(--green); color: var(--bg); }
    .current-badge  { background: rgba(74,222,128,0.15); color: var(--green); border: 1px solid rgba(74,222,128,0.3); }
    .plan-header { text-align: center; }
    .plan-name { font-size: 18px; font-weight: 700; margin-bottom: 8px; }
    .plan-price { display: flex; align-items: baseline; justify-content: center; gap: 2px; }
    .plan-dollar { font-size: 20px; font-weight: 700; color: var(--text-dim); }
    .plan-amount { font-size: 42px; font-weight: 700; color: var(--text); line-height: 1; }
    .plan-period { font-size: 14px; color: var(--text-muted); margin-left: 2px; }
    .plan-annual-note { font-size: 11px; color: var(--text-muted); margin-top: 4px; }
    .plan-features { list-style: none; display: flex; flex-direction: column; gap: 10px; flex: 1; }
    .plan-features li { display: flex; align-items: flex-start; gap: 8px; font-size: 13px; color: var(--text-dim); }
    .check { font-size: 12px; font-weight: 700; flex-shrink: 0; margin-top: 2px; }
    .plan-cta {
      width: 100%; padding: 12px; border-radius: 8px; font-size: 13px; font-weight: 600;
      cursor: pointer; border: none; transition: all 0.2s;
    }
    .plan-cta.btn-primary { background: var(--green); color: var(--bg); }
    .plan-cta.btn-primary:hover:not(:disabled) { background: #22c55e; box-shadow: 0 4px 16px rgba(74,222,128,0.3); }
    .plan-cta.btn-outline { background: transparent; border: 1px solid var(--border-mid); color: var(--text-dim); }
    .plan-cta.btn-outline:hover:not(:disabled) { border-color: var(--green); color: var(--green); }
    .plan-cta.btn-disabled { opacity: 0.5; cursor: default; }
    .plan-cta:disabled { opacity: 0.5; cursor: not-allowed; }

    /* Enterprise CTA */
    .enterprise-cta {
      background: linear-gradient(135deg, rgba(74,222,128,0.04), rgba(129,140,248,0.04));
      border: 1px solid var(--border); border-radius: 12px; padding: 28px;
      display: flex; align-items: center; justify-content: space-between;
      gap: 24px; margin-bottom: 32px; flex-wrap: wrap;
    }
    .enterprise-cta h3 { font-size: 16px; font-weight: 600; margin-bottom: 6px; }
    .enterprise-cta p  { font-size: 13px; color: var(--text-dim); line-height: 1.6; max-width: 500px; }

    /* Subscribe modal */
    .selected-plan-summary { background: rgba(74,222,128,0.05); border: 1px solid var(--border); border-radius: 10px; padding: 20px; margin-bottom: 20px; display: flex; align-items: center; justify-content: space-between; }
    .selected-plan-name  { font-size: 16px; font-weight: 700; }
    .selected-plan-price { font-size: 20px; font-weight: 700; color: var(--green); }
    .info-box { background: rgba(74,222,128,0.04); border: 1px solid var(--border); border-radius: 8px; padding: 12px; font-size: 13px; color: var(--text-dim); line-height: 1.6; }

    /* Shared modal styles */
    .modal-backdrop { position: fixed; inset: 0; background: rgba(0,0,0,0.7); z-index: 100; display: flex; align-items: center; justify-content: center; padding: 20px; }
    .modal { background: var(--bg-raised); border: 1px solid var(--border-mid); border-radius: 16px; width: 500px; max-width: 100%; }
    .modal-sm { width: 440px; }
    .modal-header { display: flex; align-items: center; justify-content: space-between; padding: 20px 24px; border-bottom: 1px solid var(--border); }
    .modal-header h2 { font-size: 18px; font-weight: 700; }
    .modal-close { background: none; border: none; color: var(--text-muted); font-size: 22px; cursor: pointer; }
    .modal-body { padding: 24px; }
    .modal-footer { display: flex; gap: 10px; justify-content: flex-end; padding: 16px 24px; border-top: 1px solid var(--border); }
  `],
})
export class BillingComponent implements OnInit {
  billing: BillingStatus | null = null;
  org: Organization | null = null;
  loading = true;
  annual = false;
  areaCount = 0;
  changingPlan = false;
  subscribing = false;
  confirmCancel = false;
  subscribeError = '';
  subscribeSuccess = '';

  plans = PLANS;
  Math = Math;

  subscribeModal = {
    open: false,
    planId: '',
  };

  constructor(private api: ApiService) {}

  ngOnInit() {
    this.api.getBillingStatus().subscribe({
      next: (b) => {
        this.billing = b;
        this.loading = false;
      },
      error: () => { this.loading = false; },
    });

    this.api.getMyOrg().subscribe({
      next: (org) => { this.org = org; },
    });

    this.api.getAreas().subscribe({
      next: (areas) => { this.areaCount = areas.length; },
    });
  }

  get maxAreas(): number {
    const plan = this.billing?.subscription_plan || 'starter';
    return { starter: 3, professional: 10, enterprise: -1 }[plan] ?? 3;
  }

  get areasUsagePct(): number {
    if (this.maxAreas === -1) return 0;
    return Math.min(100, (this.areaCount / this.maxAreas) * 100);
  }

  get hasApiAccess(): boolean {
    return ['professional', 'enterprise'].includes(this.billing?.subscription_plan || '');
  }

  get reportFrequency(): string {
    return {
      starter:      'Monthly',
      professional: 'Weekly',
      enterprise:   'Daily',
    }[this.billing?.subscription_plan || 'starter'] || 'Monthly';
  }

  isCurrent(planId: string): boolean {
    return this.billing?.subscription_plan === planId;
  }

  getPlanName(planId: string): string {
    return this.plans.find(p => p.id === planId)?.name || planId;
  }

  getPlanPrice(planId: string): number {
    const p = this.plans.find(p => p.id === planId);
    if (!p) return 0;
    return this.annual ? Math.floor(p.price * 0.8) : p.price;
  }

  selectPlan(planId: string) {
    if (this.isCurrent(planId)) return;
    this.subscribeModal = { open: true, planId };
    this.subscribeError = '';
    this.subscribeSuccess = '';
  }

  confirmSubscribe() {
    this.subscribing = true;
    this.subscribeError = '';

    const action = this.billing?.subscription_active
      ? this.api.changePlan(this.subscribeModal.planId)
      : this.api.subscribe(this.subscribeModal.planId);

    action.subscribe({
      next: (res: any) => {
        this.subscribing = false;
        if (res?.url) {
          // Redirect to Stripe checkout
          window.location.href = res.url;
        } else {
          this.subscribeSuccess = `Plan updated to ${this.getPlanName(this.subscribeModal.planId)}!`;
          if (this.billing) {
            this.billing.subscription_plan = this.subscribeModal.planId as any;
            this.billing.subscription_active = true;
          }
          setTimeout(() => { this.subscribeModal.open = false; }, 1500);
        }
      },
      error: (e: Error) => {
        this.subscribeError = e.message;
        this.subscribing = false;
      },
    });
  }

  cancelSubscription() {
    this.api.cancelSubscription().subscribe({
      next: () => {
        this.confirmCancel = false;
        if (this.billing) this.billing.subscription_active = false;
      },
      error: (e: Error) => {
        console.error('Cancel failed:', e);
        this.confirmCancel = false;
      },
    });
  }

  openPortal() {
    this.api.getBillingPortalUrl().subscribe({
      next: (res) => { window.open(res.url, '_blank'); },
      error: (e: Error) => { alert('Could not open billing portal: ' + e.message); },
    });
  }
}
