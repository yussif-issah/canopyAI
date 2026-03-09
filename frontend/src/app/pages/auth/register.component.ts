// CanopyAI — Register Page
import { Component } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { ApiService } from '../../services/api.service';

@Component({
  selector: 'app-register',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  template: `
    <div class="auth-page">
      <div class="auth-bg"></div>
      <div class="auth-card">
        <div class="auth-logo"><span class="logo-dot"></span>Canopy<em>AI</em></div>
        <h1>Create your account</h1>
        <p class="auth-sub">Start monitoring forests from orbit in minutes.</p>

        <div class="error-banner" *ngIf="errorMsg">{{ errorMsg }}</div>

        <form (ngSubmit)="register()" class="auth-form">
          <div class="form-row">
            <div class="form-group">
              <label>Full Name</label>
              <input type="text" [(ngModel)]="fullName" name="fullName"
                     placeholder="Your name" required>
            </div>
            <div class="form-group">
              <label>Work Email</label>
              <input type="email" [(ngModel)]="email" name="email"
                     placeholder="you@org.org" required>
            </div>
          </div>
          <div class="form-group">
            <label>Organization Name</label>
            <input type="text" [(ngModel)]="orgName" name="orgName"
                   placeholder="WWF, EPA, Forest Watch..." required>
          </div>
          <div class="form-group">
            <label>Organization Type</label>
            <select [(ngModel)]="orgType" name="orgType" required>
              <option value="">Select type...</option>
              <option value="NGO">Environmental NGO</option>
              <option value="Government">Government Agency</option>
              <option value="Agriculture">Agricultural Company</option>
              <option value="Carbon">Carbon Credit Verifier</option>
              <option value="Research">Research Institution</option>
              <option value="Other">Other</option>
            </select>
          </div>
          <div class="form-group">
            <label>Password</label>
            <input type="password" [(ngModel)]="password" name="password"
                   placeholder="At least 8 characters" required minlength="8">
          </div>
          <button type="submit" class="btn-primary" [disabled]="loading">
            <span *ngIf="!loading">Create Account →</span>
            <span *ngIf="loading" class="spinner"></span>
          </button>
        </form>

        <p class="auth-link">
          Already have an account? <a routerLink="/auth/login">Sign in</a>
        </p>
        <p class="trial-note">🌿 14-day free trial · No credit card required</p>
      </div>
    </div>
  `,
  styles: [`
    .auth-page {
      min-height: 100vh; display: flex; align-items: center; justify-content: center;
      background: #060c08;
    }
    .auth-bg {
      position: fixed; inset: 0;
      background: radial-gradient(ellipse at 60% 30%, rgba(74,222,128,0.05), transparent 60%);
    }
    .auth-card {
      background: #111d16; border: 1px solid rgba(74,222,128,0.2);
      border-radius: 20px; padding: 48px; width: 520px; max-width: calc(100vw - 40px);
      position: relative; z-index: 1; margin: 24px 0;
    }
    .auth-logo { font-size: 22px; font-weight: 700; color: #e8f0ea; margin-bottom: 20px; display: flex; align-items: center; gap: 10px; }
    .auth-logo em { font-style: normal; color: #4ade80; }
    .logo-dot { width: 10px; height: 10px; border-radius: 50%; background: #4ade80; }
    h1 { font-size: 26px; font-weight: 700; color: #e8f0ea; margin-bottom: 6px; }
    .auth-sub { font-size: 14px; color: #5a7060; margin-bottom: 28px; }
    .error-banner {
      background: rgba(239,68,68,0.12); border: 1px solid rgba(239,68,68,0.3);
      color: #fca5a5; border-radius: 8px; padding: 12px 16px; font-size: 13px; margin-bottom: 20px;
    }
    .auth-form { display: flex; flex-direction: column; gap: 16px; }
    .form-row { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
    @media (max-width: 480px) { .form-row { grid-template-columns: 1fr; } }
    .form-group { display: flex; flex-direction: column; gap: 6px; }
    .form-group label { font-size: 11px; letter-spacing: 0.08em; text-transform: uppercase; color: #5a7060; font-family: monospace; }
    .form-group input, .form-group select {
      background: #0a1210; border: 1px solid rgba(74,222,128,0.12);
      border-radius: 8px; padding: 12px 16px; color: #e8f0ea; font-size: 14px;
      outline: none; transition: border-color 0.2s; -webkit-appearance: none;
    }
    .form-group input:focus, .form-group select:focus { border-color: #4ade80; }
    .form-group input::placeholder { color: #3a5040; }
    .form-group select option { background: #0a1210; }
    .btn-primary {
      background: #4ade80; color: #060c08; border: none; border-radius: 8px;
      padding: 14px; font-size: 14px; font-weight: 600; cursor: pointer;
      margin-top: 8px; transition: all 0.2s; display: flex; align-items: center; justify-content: center;
    }
    .btn-primary:hover:not(:disabled) { background: #22c55e; box-shadow: 0 6px 20px rgba(74,222,128,0.3); }
    .btn-primary:disabled { opacity: 0.6; cursor: not-allowed; }
    .spinner { width: 18px; height: 18px; border: 2px solid rgba(6,12,8,0.3); border-top-color: #060c08; border-radius: 50%; animation: spin 0.7s linear infinite; }
    @keyframes spin { to { transform: rotate(360deg); } }
    .auth-link { font-size: 13px; color: #5a7060; margin-top: 16px; text-align: center; }
    .auth-link a { color: #4ade80; text-decoration: none; border-bottom: 1px solid rgba(74,222,128,0.3); }
    .trial-note { font-size: 12px; color: #3a5040; text-align: center; margin-top: 8px; }
  `],
})
export class RegisterComponent {
  fullName = ''; email = ''; orgName = ''; orgType = ''; password = '';
  loading  = false; errorMsg = '';

  constructor(private api: ApiService, private router: Router) {}

  register() {
    if (!this.fullName || !this.email || !this.orgName || !this.orgType || !this.password) return;
    this.loading = true; this.errorMsg = '';

    this.api.register({
      full_name: this.fullName, email: this.email,
      password: this.password, org_name: this.orgName, org_type: this.orgType,
    }).subscribe({
      next: () => this.router.navigate(['/dashboard']),
      error: (e: Error) => { this.errorMsg = e.message; this.loading = false; },
    });
  }
}
