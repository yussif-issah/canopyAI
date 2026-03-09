// CanopyAI — Navbar Shell Component
import { Component, OnInit } from '@angular/core';
import { CommonModule } from '@angular/common';
import { RouterOutlet, RouterLink, RouterLinkActive, Router } from '@angular/router';
import { ApiService } from '../../services/api.service';

@Component({
  selector: 'app-navbar',
  standalone: true,
  imports: [CommonModule, RouterOutlet, RouterLink, RouterLinkActive],
  template: `
    <div class="app-shell">
      <!-- SIDEBAR -->
      <aside class="sidebar" [class.collapsed]="sidebarCollapsed">
        <div class="sidebar-header">
          <div class="sidebar-logo" *ngIf="!sidebarCollapsed">
            <span class="logo-dot"></span>
            Canopy<em>AI</em>
          </div>
          <div class="sidebar-logo small" *ngIf="sidebarCollapsed">
            <span class="logo-dot"></span>
          </div>
          <button class="collapse-btn" (click)="toggleSidebar()">
            {{ sidebarCollapsed ? '→' : '←' }}
          </button>
        </div>

        <nav class="sidebar-nav">
          <a routerLink="/dashboard" routerLinkActive="active" class="nav-item">
            <span class="nav-icon">🗺️</span>
            <span class="nav-label" *ngIf="!sidebarCollapsed">Dashboard</span>
          </a>
          <a routerLink="/areas" routerLinkActive="active" class="nav-item">
            <span class="nav-icon">📍</span>
            <span class="nav-label" *ngIf="!sidebarCollapsed">Areas</span>
          </a>
          <a routerLink="/alerts" routerLinkActive="active" class="nav-item">
            <span class="nav-icon">🚨</span>
            <span class="nav-label" *ngIf="!sidebarCollapsed">Alerts</span>
            <span class="nav-badge" *ngIf="activeAlertCount > 0">{{ activeAlertCount }}</span>
          </a>
          <a routerLink="/reports" routerLinkActive="active" class="nav-item">
            <span class="nav-icon">📄</span>
            <span class="nav-label" *ngIf="!sidebarCollapsed">Reports</span>
          </a>
          <div class="nav-divider"></div>
          <a routerLink="/settings" routerLinkActive="active" class="nav-item">
            <span class="nav-icon">⚙️</span>
            <span class="nav-label" *ngIf="!sidebarCollapsed">Settings</span>
          </a>
          <a routerLink="/billing" routerLinkActive="active" class="nav-item">
            <span class="nav-icon">💳</span>
            <span class="nav-label" *ngIf="!sidebarCollapsed">Billing</span>
          </a>
        </nav>

        <div class="sidebar-footer" *ngIf="!sidebarCollapsed">
          <div class="user-chip">
            <div class="user-avatar">{{ userInitial }}</div>
            <div class="user-info">
              <div class="user-name">{{ userName }}</div>
              <div class="user-plan">{{ plan }} plan</div>
            </div>
          </div>
          <button class="logout-btn" (click)="logout()">Sign out</button>
        </div>
      </aside>

      <!-- MAIN CONTENT -->
      <main class="main-content">
        <router-outlet></router-outlet>
      </main>
    </div>
  `,
  styles: [`
    .app-shell {
      display: flex; min-height: 100vh; background: #060c08; color: #e8f0ea;
      font-family: 'Geist', system-ui, sans-serif;
    }
    .sidebar {
      width: 240px; min-height: 100vh; background: #0a1210;
      border-right: 1px solid rgba(74,222,128,0.1);
      display: flex; flex-direction: column; transition: width 0.3s ease;
      flex-shrink: 0; position: sticky; top: 0; height: 100vh;
    }
    .sidebar.collapsed { width: 60px; }
    .sidebar-header {
      padding: 20px 16px; display: flex; align-items: center; justify-content: space-between;
      border-bottom: 1px solid rgba(74,222,128,0.08); min-height: 64px;
    }
    .sidebar-logo { font-size: 18px; font-weight: 700; color: #e8f0ea; display: flex; align-items: center; gap: 8px; }
    .sidebar-logo.small { justify-content: center; }
    .sidebar-logo em { font-style: normal; color: #4ade80; }
    .logo-dot { width: 8px; height: 8px; border-radius: 50%; background: #4ade80; box-shadow: 0 0 6px rgba(74,222,128,0.5); flex-shrink: 0; }
    .collapse-btn {
      background: none; border: 1px solid rgba(74,222,128,0.15); color: #5a7060;
      border-radius: 4px; padding: 4px 8px; cursor: pointer; font-size: 12px;
      transition: all 0.2s; flex-shrink: 0;
    }
    .collapse-btn:hover { border-color: #4ade80; color: #4ade80; }
    .sidebar-nav { flex: 1; padding: 12px 8px; display: flex; flex-direction: column; gap: 4px; overflow-y: auto; }
    .nav-item {
      display: flex; align-items: center; gap: 12px; padding: 10px 12px; border-radius: 8px;
      color: #a8bfac; text-decoration: none; font-size: 14px; transition: all 0.2s;
      position: relative;
    }
    .nav-item:hover { background: rgba(74,222,128,0.06); color: #e8f0ea; }
    .nav-item.active { background: rgba(74,222,128,0.12); color: #4ade80; }
    .nav-icon { font-size: 18px; flex-shrink: 0; width: 20px; text-align: center; }
    .nav-label { white-space: nowrap; overflow: hidden; }
    .nav-badge {
      background: #ef4444; color: white; font-size: 10px; font-weight: 700;
      border-radius: 10px; padding: 2px 6px; margin-left: auto;
    }
    .nav-divider { height: 1px; background: rgba(74,222,128,0.08); margin: 8px 4px; }
    .sidebar-footer { padding: 16px; border-top: 1px solid rgba(74,222,128,0.08); }
    .user-chip { display: flex; align-items: center; gap: 10px; margin-bottom: 12px; }
    .user-avatar {
      width: 32px; height: 32px; border-radius: 50%; background: rgba(74,222,128,0.12);
      border: 1px solid rgba(74,222,128,0.3); display: flex; align-items: center; justify-content: center;
      font-size: 12px; font-weight: 600; color: #4ade80; flex-shrink: 0;
    }
    .user-name { font-size: 13px; font-weight: 500; color: #e8f0ea; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .user-plan { font-size: 10px; color: #5a7060; text-transform: uppercase; letter-spacing: 0.06em; font-family: monospace; }
    .logout-btn {
      width: 100%; background: none; border: 1px solid rgba(74,222,128,0.1);
      color: #5a7060; border-radius: 6px; padding: 8px; font-size: 12px; cursor: pointer;
      transition: all 0.2s;
    }
    .logout-btn:hover { border-color: #ef4444; color: #ef4444; }
    .main-content { flex: 1; overflow-y: auto; min-width: 0; }

    @media (max-width: 768px) {
      .sidebar { position: fixed; z-index: 50; left: 0; top: 0; transform: translateX(-100%); }
      .sidebar.open { transform: translateX(0); }
      .main-content { margin-left: 0; width: 100%; }
    }
  `],
})
export class NavbarComponent implements OnInit {
  sidebarCollapsed = false;
  activeAlertCount = 0;
  userName    = '';
  userInitial = '?';
  plan        = 'starter';

  constructor(private api: ApiService, private router: Router) {}

  ngOnInit() {
    this.api.getMe().subscribe({
      next: (user) => {
        this.userName    = user.full_name;
        this.userInitial = user.full_name.charAt(0).toUpperCase();
      },
    });
    this.api.getMyOrg().subscribe({
      next: (org) => { this.plan = org.subscription_plan; },
    });
    this.api.getAlerts({ status: 'active', limit: 1 }).subscribe({
      next: (alerts) => { this.activeAlertCount = alerts.length; },
    });
  }

  toggleSidebar() { this.sidebarCollapsed = !this.sidebarCollapsed; }

  logout() {
    this.api.logout();
    this.router.navigate(['/auth/login']);
  }
}
