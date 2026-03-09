// CanopyAI — Login Page
import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { FormsModule } from '@angular/forms';
import { Router, RouterLink, ActivatedRoute } from '@angular/router';
import { ApiService } from '../../services/api.service';

@Component({
  selector: 'app-login',
  standalone: true,
  imports: [CommonModule, FormsModule, RouterLink],
  template: `
    <div class="auth-page">
      <div class="auth-bg"></div>
      <div class="auth-card">
        <div class="auth-logo">
          <span class="logo-dot"></span>
          Canopy<em>AI</em>
        </div>
        <h1>Sign in</h1>
        <p class="auth-sub">Monitor forests from orbit. No data scientist required.</p>

        <div class="error-banner" *ngIf="errorMsg">{{ errorMsg }}</div>

        <form (ngSubmit)="login()" class="auth-form">
          <div class="form-group">
            <label>Work Email</label>
            <input type="email" [(ngModel)]="email" name="email"
                   placeholder="you@organization.org" required autocomplete="email">
          </div>
          <div class="form-group">
            <label>Password</label>
            <input type="password" [(ngModel)]="password" name="password"
                   placeholder="Your password" required autocomplete="current-password">
          </div>
          <button type="submit" class="btn-primary" [disabled]="loading">
            <span *ngIf="!loading">Sign In →</span>
            <span *ngIf="loading" class="spinner"></span>
          </button>
        </form>

        <p class="auth-link">
          Don't have an account? <a routerLink="/auth/register">Register your organization</a>
        </p>
      </div>
    </div>
  `,
  styles: [`
    .auth-page {
      min-height: 100vh; display: flex; align-items: center; justify-content: center;
      background: #060c08; position: relative; overflow: hidden;
    }
    .auth-bg {
      position: absolute; inset: 0;
      background: radial-gradient(ellipse at 50% 50%, rgba(74,222,128,0.06), transparent 70%);
    }
    .auth-card {
      background: #111d16; border: 1px solid rgba(74,222,128,0.2);
      border-radius: 20px; padding: 48px; width: 420px; max-width: calc(100vw - 40px);
      position: relative; z-index: 1;
    }
    .auth-logo {
      font-size: 22px; font-weight: 700; color: #e8f0ea; margin-bottom: 24px;
      display: flex; align-items: center; gap: 10px;
    }
    .auth-logo em { font-style: normal; color: #4ade80; }
    .logo-dot {
      width: 10px; height: 10px; border-radius: 50%; background: #4ade80;
      box-shadow: 0 0 8px rgba(74,222,128,0.6);
    }
    h1 { font-size: 28px; font-weight: 700; color: #e8f0ea; margin-bottom: 8px; }
    .auth-sub { font-size: 14px; color: #5a7060; margin-bottom: 28px; }
    .error-banner {
      background: rgba(239,68,68,0.12); border: 1px solid rgba(239,68,68,0.3);
      color: #fca5a5; border-radius: 8px; padding: 12px 16px;
      font-size: 13px; margin-bottom: 20px;
    }
    .auth-form { display: flex; flex-direction: column; gap: 18px; }
    .form-group { display: flex; flex-direction: column; gap: 6px; }
    .form-group label { font-size: 11px; letter-spacing: 0.08em; text-transform: uppercase; color: #5a7060; font-family: monospace; }
    .form-group input {
      background: #0a1210; border: 1px solid rgba(74,222,128,0.12);
      border-radius: 8px; padding: 12px 16px; color: #e8f0ea; font-size: 14px;
      outline: none; transition: border-color 0.2s;
    }
    .form-group input:focus { border-color: #4ade80; box-shadow: 0 0 0 3px rgba(74,222,128,0.1); }
    .form-group input::placeholder { color: #3a5040; }
    .btn-primary {
      background: #4ade80; color: #060c08; border: none; border-radius: 8px;
      padding: 14px; font-size: 14px; font-weight: 600; cursor: pointer;
      margin-top: 8px; transition: all 0.2s; display: flex; align-items: center; justify-content: center;
    }
    .btn-primary:hover:not(:disabled) { background: #22c55e; transform: translateY(-1px); box-shadow: 0 6px 20px rgba(74,222,128,0.3); }
    .btn-primary:disabled { opacity: 0.6; cursor: not-allowed; }
    .spinner {
      width: 18px; height: 18px; border: 2px solid rgba(6,12,8,0.3); border-top-color: #060c08;
      border-radius: 50%; animation: spin 0.7s linear infinite;
    }
    @keyframes spin { to { transform: rotate(360deg); } }
    .auth-link { font-size: 13px; color: #5a7060; margin-top: 20px; text-align: center; }
    .auth-link a { color: #4ade80; text-decoration: none; border-bottom: 1px solid rgba(74,222,128,0.3); }
    .auth-link a:hover { border-color: #4ade80; }
  `],
})
export class LoginComponent implements OnInit {
  email    = '';
  password = '';
  loading  = false;
  errorMsg = '';
  returnUrl = '/dashboard';

  constructor(
    private api: ApiService,
    private router: Router,
    private route: ActivatedRoute,
  ) {}

  ngOnInit() {
    this.returnUrl = this.route.snapshot.queryParams['returnUrl'] || '/dashboard';
  }

  login() {
    if (!this.email || !this.password) return;
    this.loading  = true;
    this.errorMsg = '';

    this.api.login(this.email, this.password).subscribe({
      next: () => this.router.navigateByUrl(this.returnUrl),
      error: (e: Error) => {
        this.errorMsg = e.message;
        this.loading  = false;
      },
    });
  }
}
