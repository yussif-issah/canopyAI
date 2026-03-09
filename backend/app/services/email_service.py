"""
CanopyAI — Email Service
HTML email templates using Jinja2
"""
from jinja2 import Environment, BaseLoader
from models.models import Alert, Organization


ALERT_EMAIL_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<style>
  body { font-family: -apple-system, sans-serif; background: #f5f5f5; margin: 0; padding: 0; }
  .wrapper { max-width: 600px; margin: 0 auto; background: #fff; }
  .header { background: #0a1210; padding: 32px 40px; }
  .logo { color: #4ade80; font-size: 22px; font-weight: 700; letter-spacing: 0.05em; }
  .badge { display: inline-block; padding: 6px 14px; border-radius: 4px; font-size: 12px;
           font-weight: 600; letter-spacing: 0.08em; text-transform: uppercase; margin-top: 16px; }
  .badge-critical { background: #7f1d1d; color: #fca5a5; }
  .badge-warning  { background: #7c2d12; color: #fdba74; }
  .badge-info     { background: #1e3a5f; color: #93c5fd; }
  .body { padding: 40px; }
  h1 { font-size: 24px; color: #111; margin: 0 0 16px; }
  p  { font-size: 15px; color: #444; line-height: 1.7; margin: 0 0 16px; }
  .stats { background: #f8f8f8; border-radius: 8px; padding: 20px; margin: 24px 0; }
  .stat-row { display: flex; justify-content: space-between; padding: 8px 0;
              border-bottom: 1px solid #eee; font-size: 14px; }
  .stat-row:last-child { border-bottom: none; }
  .stat-label { color: #666; }
  .stat-value { font-weight: 600; color: #111; }
  .cta { display: inline-block; background: #4ade80; color: #0a1210;
         padding: 14px 28px; border-radius: 8px; font-weight: 600;
         font-size: 14px; text-decoration: none; margin: 8px 0; }
  .footer { background: #f8f8f8; padding: 24px 40px; font-size: 12px; color: #999; }
</style>
</head>
<body>
<div class="wrapper">
  <div class="header">
    <div class="logo">Canopy<span style="color:#fff">AI</span></div>
    <div class="badge badge-{{ severity }}">{{ severity }} alert</div>
  </div>
  <div class="body">
    <h1>{{ title }}</h1>
    <p>{{ description }}</p>
    <div class="stats">
      <div class="stat-row">
        <span class="stat-label">Area Affected</span>
        <span class="stat-value">{{ change_ha }} hectares</span>
      </div>
      <div class="stat-row">
        <span class="stat-label">Change Type</span>
        <span class="stat-value">{{ change_type }}</span>
      </div>
      <div class="stat-row">
        <span class="stat-label">Detected At</span>
        <span class="stat-value">{{ detected_at }}</span>
      </div>
      <div class="stat-row">
        <span class="stat-label">Organization</span>
        <span class="stat-value">{{ org_name }}</span>
      </div>
    </div>
    <a href="https://app.canopyai.io/alerts/{{ alert_id }}" class="cta">
      View Alert in Dashboard →
    </a>
  </div>
  <div class="footer">
    <p>You received this alert because you are a member of {{ org_name }} on CanopyAI.</p>
    <p>CanopyAI · Satellite Forest Intelligence · canopyai.io</p>
  </div>
</div>
</body>
</html>
"""

WELCOME_EMAIL_TEMPLATE = """
<!DOCTYPE html>
<html>
<head><meta charset="UTF-8">
<style>
  body { font-family: -apple-system, sans-serif; background: #f5f5f5; margin: 0; }
  .wrapper { max-width: 600px; margin: 0 auto; background: #fff; }
  .header  { background: #0a1210; padding: 40px; text-align: center; }
  .logo    { color: #4ade80; font-size: 28px; font-weight: 700; }
  .body    { padding: 40px; }
  h1 { font-size: 26px; color: #111; margin-bottom: 16px; }
  p  { font-size: 15px; color: #444; line-height: 1.7; }
  .cta { display: inline-block; background: #4ade80; color: #0a1210;
         padding: 14px 32px; border-radius: 8px; font-weight: 600; text-decoration: none; margin-top: 16px; }
  .steps { margin: 24px 0; }
  .step { display: flex; gap: 16px; margin-bottom: 16px; align-items: flex-start; }
  .step-num { background: #0a1210; color: #4ade80; width: 28px; height: 28px; border-radius: 50%;
              display: flex; align-items: center; justify-content: center;
              font-size: 12px; font-weight: 700; flex-shrink: 0; }
  .footer { background: #f8f8f8; padding: 24px 40px; font-size: 12px; color: #999; }
</style>
</head>
<body>
<div class="wrapper">
  <div class="header"><div class="logo">CanopyAI 🌿</div></div>
  <div class="body">
    <h1>Welcome to CanopyAI, {{ name }}!</h1>
    <p>You're now monitoring forests from orbit. Here's how to get started:</p>
    <div class="steps">
      <div class="step">
        <div class="step-num">1</div>
        <div><strong>Draw your first area</strong> — use the interactive map to define the forest you want to monitor.</div>
      </div>
      <div class="step">
        <div class="step-num">2</div>
        <div><strong>Set your alert thresholds</strong> — decide how many hectares of change should trigger an alert.</div>
      </div>
      <div class="step">
        <div class="step-num">3</div>
        <div><strong>Configure notifications</strong> — choose email, SMS, Slack, or webhook delivery.</div>
      </div>
    </div>
    <a href="https://app.canopyai.io/dashboard" class="cta">Go to Dashboard →</a>
  </div>
  <div class="footer"><p>CanopyAI · Satellite Forest Intelligence · canopyai.io</p></div>
</div>
</body>
</html>
"""

REPORT_READY_TEMPLATE = """
<!DOCTYPE html>
<html>
<head><meta charset="UTF-8">
<style>
  body { font-family: -apple-system, sans-serif; background: #f5f5f5; margin: 0; }
  .wrapper { max-width: 600px; margin: 0 auto; background: #fff; }
  .header { background: #0a1210; padding: 32px 40px; }
  .logo   { color: #4ade80; font-size: 22px; font-weight: 700; }
  .body   { padding: 40px; }
  h1 { font-size: 24px; color: #111; margin-bottom: 16px; }
  p  { font-size: 15px; color: #444; line-height: 1.7; }
  .cta { display: inline-block; background: #0a1210; color: #4ade80;
         padding: 14px 28px; border-radius: 8px; font-weight: 600; text-decoration: none; }
  .footer { background: #f8f8f8; padding: 24px 40px; font-size: 12px; color: #999; }
</style>
</head>
<body>
<div class="wrapper">
  <div class="header"><div class="logo">CanopyAI</div></div>
  <div class="body">
    <h1>Your {{ report_type }} report is ready</h1>
    <p>{{ org_name }}'s monitoring report for {{ period }} has been generated and is ready to download.</p>
    <p><strong>Report:</strong> {{ report_title }}</p>
    <br>
    <a href="{{ pdf_url }}" class="cta">Download PDF Report →</a>
  </div>
  <div class="footer"><p>CanopyAI · canopyai.io</p></div>
</div>
</body>
</html>
"""


class EmailService:

    @staticmethod
    def render_alert_email(alert: Alert, organization: Organization) -> str:
        env = Environment(loader=BaseLoader())
        tmpl = env.from_string(ALERT_EMAIL_TEMPLATE)
        return tmpl.render(
            title=alert.title,
            description=alert.description,
            severity=alert.severity.value,
            change_ha=f"{alert.change_ha:.1f}" if alert.change_ha else "N/A",
            change_type=alert.change_type or "N/A",
            detected_at=alert.created_at.strftime("%Y-%m-%d %H:%M UTC"),
            org_name=organization.name,
            alert_id=alert.id,
        )

    @staticmethod
    def render_welcome_email(user_name: str, org_name: str) -> str:
        env = Environment(loader=BaseLoader())
        tmpl = env.from_string(WELCOME_EMAIL_TEMPLATE)
        return tmpl.render(name=user_name, org_name=org_name)

    @staticmethod
    def render_report_ready_email(
        org_name: str, report_title: str, report_type: str,
        period: str, pdf_url: str
    ) -> str:
        env = Environment(loader=BaseLoader())
        tmpl = env.from_string(REPORT_READY_TEMPLATE)
        return tmpl.render(
            org_name=org_name, report_title=report_title,
            report_type=report_type, period=period, pdf_url=pdf_url,
        )

    @staticmethod
    async def send_email(to: str, subject: str, html: str):
        import resend
        from app.core.config import settings
        if not settings.RESEND_API_KEY:
            return
        resend.api_key = settings.RESEND_API_KEY
        try:
            resend.Emails.send({
                "from":    f"{settings.EMAIL_FROM_NAME} <{settings.EMAIL_FROM}>",
                "to":      to,
                "subject": subject,
                "html":    html,
            })
        except Exception as e:
            from loguru import logger
            logger.error(f"Email send failed to {to}: {e}")
