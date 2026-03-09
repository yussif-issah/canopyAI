"""
CanopyAI — Report Generation Service
Produces PDF monitoring reports using WeasyPrint + Matplotlib
"""
import io
import os
import base64
import tempfile
from datetime import datetime
from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_
from loguru import logger
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from jinja2 import Environment, BaseLoader
import weasyprint

from models.models import (
    Report, Analysis, Alert, AreaOfInterest,
    Organization, ReportStatus, ReportType
)
from services.storage_service import StorageService


REPORT_HTML_TEMPLATE = """
<!DOCTYPE html>
<html>
<head>
<meta charset="UTF-8">
<style>
  @page { size: A4; margin: 20mm 18mm; }
  * { box-sizing: border-box; }
  body { font-family: -apple-system, 'Helvetica Neue', sans-serif;
         color: #1a1a1a; font-size: 10pt; line-height: 1.5; }

  /* ── Cover ── */
  .cover { height: 100vh; display: flex; flex-direction: column;
           justify-content: space-between; page-break-after: always; }
  .cover-header { background: #0a1210; color: white; padding: 40px;
                  border-radius: 12px; }
  .cover-logo   { color: #4ade80; font-size: 28px; font-weight: 700; margin-bottom: 8px; }
  .cover-subtitle { color: rgba(255,255,255,0.6); font-size: 13px; }
  .cover-title  { font-size: 28px; font-weight: 700; margin: 40px 0 12px; color: #111; }
  .cover-meta   { font-size: 12px; color: #666; }
  .cover-org    { font-size: 18px; font-weight: 600; color: #111; margin-top: 8px; }

  /* ── Section headings ── */
  h1 { font-size: 20px; font-weight: 700; color: #0a1210; border-bottom: 2px solid #4ade80;
       padding-bottom: 8px; margin: 32px 0 16px; }
  h2 { font-size: 15px; font-weight: 600; color: #111; margin: 24px 0 10px; }
  h3 { font-size: 12px; font-weight: 600; color: #444; margin: 16px 0 8px;
       text-transform: uppercase; letter-spacing: 0.06em; }

  /* ── Summary stats ── */
  .stats-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; margin: 20px 0; }
  .stat-box   { background: #f4f9f4; border: 1px solid #d4edda; border-radius: 8px;
                padding: 16px; text-align: center; }
  .stat-num   { font-size: 26px; font-weight: 700; color: #16a34a; }
  .stat-num.red { color: #dc2626; }
  .stat-num.orange { color: #ea580c; }
  .stat-label { font-size: 11px; color: #666; margin-top: 4px; }

  /* ── Tables ── */
  table  { width: 100%; border-collapse: collapse; margin: 12px 0; font-size: 10pt; }
  th     { background: #0a1210; color: white; padding: 8px 10px;
           text-align: left; font-size: 10px; letter-spacing: 0.05em; text-transform: uppercase; }
  td     { padding: 8px 10px; border-bottom: 1px solid #eee; }
  tr:nth-child(even) td { background: #f9f9f9; }

  /* ── Alert badges ── */
  .badge { display: inline-block; padding: 3px 10px; border-radius: 4px;
           font-size: 9px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.06em; }
  .badge-critical { background: #fee2e2; color: #dc2626; }
  .badge-warning  { background: #ffedd5; color: #ea580c; }
  .badge-information { background: #dbeafe; color: #2563eb; }

  /* ── Charts ── */
  .chart-container { margin: 20px 0; page-break-inside: avoid; }
  .chart-container img { width: 100%; max-height: 280px; }

  /* ── Land cover ── */
  .lc-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin: 12px 0; }
  .lc-box  { border: 1px solid #e5e7eb; border-radius: 6px; padding: 12px; }
  .lc-color { width: 12px; height: 12px; border-radius: 2px; display: inline-block; margin-right: 6px; }
  .lc-name  { font-size: 11px; font-weight: 600; color: #333; }
  .lc-ha    { font-size: 18px; font-weight: 700; color: #111; margin: 4px 0; }
  .lc-pct   { font-size: 10px; color: #888; }

  /* ── Methodology ── */
  .method-box { background: #f8fdf8; border-left: 3px solid #4ade80;
                padding: 16px; border-radius: 0 8px 8px 0; margin: 16px 0; }
  .method-box p { margin: 0; font-size: 10pt; }

  /* ── Footer ── */
  .footer-line { margin-top: 32px; padding-top: 12px;
                 border-top: 1px solid #eee; font-size: 9px; color: #999;
                 display: flex; justify-content: space-between; }

  .page-break { page-break-after: always; }
</style>
</head>
<body>

<!-- ══ COVER PAGE ══ -->
<div class="cover">
  <div>
    <div class="cover-header">
      <div class="cover-logo">CanopyAI</div>
      <div class="cover-subtitle">Satellite Forest Intelligence Platform</div>
    </div>
    <div class="cover-title">{{ report_title }}</div>
    <div class="cover-org">{{ org_name }}</div>
    <div class="cover-meta">
      Period: {{ period_start }} — {{ period_end }}<br>
      Generated: {{ generated_at }}<br>
      Report Type: {{ report_type }}<br>
      Data Source: ESA Sentinel-2 (10m resolution)<br>
      AI Model: Grid Attention Transformer (GAT) v1.0
    </div>
  </div>
  <div class="footer-line">
    <span>CanopyAI · canopyai.io</span>
    <span>Confidential — {{ org_name }}</span>
  </div>
</div>

<!-- ══ EXECUTIVE SUMMARY ══ -->
<h1>Executive Summary</h1>

<div class="stats-grid">
  <div class="stat-box">
    <div class="stat-num">{{ total_area_ha }}</div>
    <div class="stat-label">Total Hectares Monitored</div>
  </div>
  <div class="stat-box">
    <div class="stat-num {{ 'red' if deforestation_ha > 0 else '' }}">{{ deforestation_ha }}</div>
    <div class="stat-label">Hectares Deforested</div>
  </div>
  <div class="stat-box">
    <div class="stat-num {{ 'orange' if active_alerts > 0 else '' }}">{{ active_alerts }}</div>
    <div class="stat-label">Alerts This Period</div>
  </div>
  <div class="stat-box">
    <div class="stat-num">{{ avg_forest_cover }}%</div>
    <div class="stat-label">Average Forest Cover</div>
  </div>
  <div class="stat-box">
    <div class="stat-num">{{ analyses_count }}</div>
    <div class="stat-label">Satellite Passes Analyzed</div>
  </div>
  <div class="stat-box">
    <div class="stat-num">{{ areas_count }}</div>
    <div class="stat-label">Areas Monitored</div>
  </div>
</div>

<p>{{ executive_summary }}</p>

<!-- ══ FOREST COVER TREND ══ -->
<h1>Forest Cover Trends</h1>
{% if trend_chart %}
<div class="chart-container">
  <img src="data:image/png;base64,{{ trend_chart }}" alt="Forest Cover Trend">
</div>
{% endif %}

<!-- ══ AREAS OF INTEREST ══ -->
<h1>Monitored Areas</h1>
{% for area in areas %}
<h2>{{ area.name }}</h2>
<table>
  <tr><th>Metric</th><th>Value</th></tr>
  <tr><td>Total Area</td><td>{{ area.area_ha }} ha</td></tr>
  <tr><td>Current Forest Cover</td><td>{{ area.forest_cover_pct }}%</td></tr>
  <tr><td>Forest Change This Period</td><td>{{ area.forest_change_ha }} ha</td></tr>
  <tr><td>Risk Level</td><td>{{ area.risk_level }}</td></tr>
  <tr><td>Deforestation Detected</td><td>{{ area.deforestation_ha }} ha</td></tr>
  <tr><td>Analyses Completed</td><td>{{ area.analyses_count }}</td></tr>
  <tr><td>Last Analysis</td><td>{{ area.last_analysis }}</td></tr>
</table>

{% if area.lc_chart %}
<div class="chart-container">
  <img src="data:image/png;base64,{{ area.lc_chart }}" alt="Land Cover — {{ area.name }}">
</div>
{% endif %}
{% endfor %}

<!-- ══ ALERTS ══ -->
<h1>Alerts & Events</h1>
{% if alerts %}
<table>
  <tr>
    <th>Date</th><th>Area</th><th>Type</th><th>Severity</th><th>Area (ha)</th><th>Status</th>
  </tr>
  {% for alert in alerts %}
  <tr>
    <td>{{ alert.date }}</td>
    <td>{{ alert.area_name }}</td>
    <td>{{ alert.change_type }}</td>
    <td><span class="badge badge-{{ alert.severity }}">{{ alert.severity }}</span></td>
    <td>{{ alert.change_ha }}</td>
    <td>{{ alert.status }}</td>
  </tr>
  {% endfor %}
</table>
{% else %}
<p>No alerts were triggered during this monitoring period. 🌿</p>
{% endif %}

<!-- ══ METHODOLOGY ══ -->
<h1>Methodology</h1>
<div class="method-box">
  <p><strong>Data Source:</strong> European Space Agency Sentinel-2 MSI Level-2A Surface Reflectance imagery,
  acquired at 10-meter spatial resolution with a 5-day revisit cycle.</p>
</div>
<div class="method-box">
  <p><strong>AI Model:</strong> Grid Attention Transformer (GAT) — a transformer-based spatio-temporal model
  developed at the University of Rhode Island AI & Geospatial Computing Lab. Published at ACM SIGSPATIAL
  GeoIndustry '25. The model processes multi-temporal Sentinel-2 data to classify land cover and predict
  vegetation risk with 92% accuracy.</p>
</div>
<div class="method-box">
  <p><strong>Change Detection:</strong> Deforestation events are defined as pixels where forest land cover
  transitions to non-forest (NDVI drop > 0.20) between consecutive analysis periods. Areas are quantified
  in hectares at 10m resolution.</p>
</div>
<div class="method-box">
  <p><strong>Risk Forecasting:</strong> The GAT temporal attention mechanism captures seasonal and
  inter-annual patterns to predict short-term (30-day, 90-day) deforestation risk.</p>
</div>

<!-- ══ FOOTER ══ -->
<div class="footer-line">
  <span>CanopyAI Monitoring Report — {{ org_name }}</span>
  <span>Generated {{ generated_at }} · canopyai.io</span>
</div>

</body>
</html>
"""


class ReportService:

    @staticmethod
    async def generate_report(
        db: AsyncSession,
        report_id: int,
    ) -> Optional[Report]:
        """Generate a full PDF monitoring report."""
        report = await db.get(Report, report_id)
        if not report:
            return None

        org = await db.get(Organization, report.organization_id)

        try:
            # ── Fetch all analyses in period ──
            stmt = select(Analysis).join(AreaOfInterest).where(
                and_(
                    AreaOfInterest.organization_id == report.organization_id,
                    Analysis.analysis_date >= report.period_start,
                    Analysis.analysis_date <= report.period_end,
                    Analysis.status == "completed",
                )
            ).order_by(Analysis.analysis_date)
            result = await db.execute(stmt)
            analyses = result.scalars().all()

            # ── Fetch all alerts in period ──
            alert_stmt = select(Alert).where(
                and_(
                    Alert.organization_id == report.organization_id,
                    Alert.created_at >= report.period_start,
                    Alert.created_at <= report.period_end,
                )
            ).order_by(Alert.created_at.desc())
            alert_result = await db.execute(alert_stmt)
            alerts = alert_result.scalars().all()

            # ── Fetch areas ──
            area_stmt = select(AreaOfInterest).where(
                AreaOfInterest.organization_id == report.organization_id
            )
            area_result = await db.execute(area_stmt)
            areas = area_result.scalars().all()

            # ── Build template context ──
            context = await ReportService._build_context(
                report, org, analyses, alerts, areas
            )

            # ── Render HTML ──
            env  = Environment(loader=BaseLoader())
            tmpl = env.from_string(REPORT_HTML_TEMPLATE)
            html = tmpl.render(**context)

            # ── Convert to PDF ──
            pdf_bytes = weasyprint.HTML(string=html).write_pdf()

            # ── Upload to storage ──
            filename  = f"reports/{report.organization_id}/{report_id}_{datetime.utcnow().strftime('%Y%m%d')}.pdf"
            pdf_url   = await StorageService.upload_bytes(
                data=pdf_bytes,
                path=filename,
                content_type="application/pdf",
            )

            report.status          = ReportStatus.READY
            report.pdf_url         = pdf_url
            report.file_size_bytes = len(pdf_bytes)
            report.summary         = {
                "total_area_ha":    context["total_area_ha"],
                "deforestation_ha": context["deforestation_ha"],
                "active_alerts":    context["active_alerts"],
                "analyses_count":   context["analyses_count"],
            }

            await db.commit()
            logger.info(f"Report {report_id} generated: {pdf_url}")
            return report

        except Exception as e:
            logger.error(f"Report generation failed for {report_id}: {e}")
            report.status        = ReportStatus.FAILED
            report.error_message = str(e)
            await db.commit()
            return report

    @staticmethod
    async def _build_context(report, org, analyses, alerts, areas) -> dict:
        """Build the Jinja2 template context."""
        total_deforestation = sum(
            (a.deforestation_ha or 0) for a in analyses
        )
        avg_forest = 0.0
        if analyses:
            vals = [a.forest_cover_pct for a in analyses if a.forest_cover_pct]
            avg_forest = round(sum(vals) / len(vals), 1) if vals else 0.0

        total_area = sum((a.area_ha or 0) for a in areas)

        # ── Per-area summaries ──
        area_summaries = []
        for area in areas:
            area_analyses = [a for a in analyses if a.area_id == area.id]
            area_alerts   = [al for al in alerts if al.area_id == area.id]
            defor_ha = sum((a.deforestation_ha or 0) for a in area_analyses)
            change_ha = sum((a.forest_change_ha or 0) for a in area_analyses)
            latest   = area_analyses[-1] if area_analyses else None

            lc_chart = None
            if latest:
                lc_chart = ReportService._make_land_cover_chart(latest)

            area_summaries.append({
                "name":            area.name,
                "area_ha":         round(area.area_ha or 0, 1),
                "forest_cover_pct": latest.forest_cover_pct if latest else "N/A",
                "forest_change_ha": round(change_ha, 2),
                "deforestation_ha": round(defor_ha, 2),
                "risk_level":       latest.risk_level if latest else "N/A",
                "analyses_count":   len(area_analyses),
                "last_analysis":    latest.analysis_date.strftime("%Y-%m-%d") if latest else "N/A",
                "lc_chart":         lc_chart,
            })

        # ── Alert summaries ──
        alert_rows = []
        for al in alerts:
            area_name = next((a.name for a in areas if a.id == al.area_id), "Unknown")
            alert_rows.append({
                "date":        al.created_at.strftime("%Y-%m-%d"),
                "area_name":   area_name,
                "change_type": al.change_type or "N/A",
                "severity":    al.severity.value,
                "change_ha":   f"{al.change_ha:.1f}" if al.change_ha else "N/A",
                "status":      al.status.value,
            })

        # ── Trend chart ──
        trend_chart = None
        if analyses:
            trend_chart = ReportService._make_trend_chart(analyses)

        # ── Executive summary ──
        if total_deforestation > 0:
            exec_summary = (
                f"During the period {report.period_start.strftime('%B %d, %Y')} to "
                f"{report.period_end.strftime('%B %d, %Y')}, CanopyAI detected "
                f"{total_deforestation:.1f} hectares of deforestation across "
                f"{len(areas)} monitored area(s). {len(alerts)} alert(s) were generated. "
                f"Average forest cover across all monitored areas was {avg_forest}%."
            )
        else:
            exec_summary = (
                f"During the period {report.period_start.strftime('%B %d, %Y')} to "
                f"{report.period_end.strftime('%B %d, %Y')}, no significant deforestation "
                f"events were detected across {len(areas)} monitored area(s). "
                f"Average forest cover was {avg_forest}%."
            )

        return {
            "report_title":    report.title,
            "org_name":        org.name,
            "report_type":     report.report_type.value,
            "period_start":    report.period_start.strftime("%B %d, %Y"),
            "period_end":      report.period_end.strftime("%B %d, %Y"),
            "generated_at":    datetime.utcnow().strftime("%Y-%m-%d %H:%M UTC"),
            "total_area_ha":   round(total_area, 0),
            "deforestation_ha": round(total_deforestation, 1),
            "active_alerts":   len(alerts),
            "avg_forest_cover": avg_forest,
            "analyses_count":  len(analyses),
            "areas_count":     len(areas),
            "executive_summary": exec_summary,
            "areas":           area_summaries,
            "alerts":          alert_rows,
            "trend_chart":     trend_chart,
        }

    @staticmethod
    def _make_trend_chart(analyses) -> str:
        """Generate forest cover trend chart as base64 PNG."""
        try:
            from collections import defaultdict
            import statistics

            date_to_cover = defaultdict(list)
            for a in analyses:
                if a.forest_cover_pct:
                    date_to_cover[a.analysis_date.date()].append(a.forest_cover_pct)

            if len(date_to_cover) < 2:
                return None

            dates  = sorted(date_to_cover.keys())
            values = [statistics.mean(date_to_cover[d]) for d in dates]

            fig, ax = plt.subplots(figsize=(10, 3.5))
            ax.fill_between(dates, values, alpha=0.15, color="#4ade80")
            ax.plot(dates, values, color="#16a34a", linewidth=2.5, marker="o", markersize=4)
            ax.set_ylabel("Forest Cover (%)", fontsize=10)
            ax.set_title("Forest Cover Over Time", fontsize=12, fontweight="bold", pad=12)
            ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
            ax.xaxis.set_major_locator(mdates.AutoDateLocator())
            ax.set_ylim(0, 100)
            ax.grid(True, alpha=0.3, linestyle="--")
            ax.spines["top"].set_visible(False)
            ax.spines["right"].set_visible(False)
            fig.autofmt_xdate()
            fig.tight_layout()

            buf = io.BytesIO()
            fig.savefig(buf, format="png", dpi=150, bbox_inches="tight")
            plt.close(fig)
            return base64.b64encode(buf.getvalue()).decode()
        except Exception as e:
            logger.error(f"Trend chart generation failed: {e}")
            return None

    @staticmethod
    def _make_land_cover_chart(analysis: Analysis) -> str:
        """Generate land cover pie chart as base64 PNG."""
        try:
            labels, sizes, colors = [], [], []
            mapping = {
                "forest":          ("#16a34a", "Forest"),
                "degraded_forest": ("#65a30d", "Degraded Forest"),
                "agriculture":     ("#eab308", "Agriculture"),
                "urban":           ("#64748b", "Urban"),
                "water":           ("#0ea5e9", "Water"),
                "bare_soil":       ("#d97706", "Bare Soil"),
            }
            for field, (color, label) in mapping.items():
                val = getattr(analysis, f"{field}_ha", None) or 0
                if val > 0:
                    sizes.append(val)
                    labels.append(f"{label}\n{val:.0f}ha")
                    colors.append(color)

            if not sizes:
                return None

            fig, ax = plt.subplots(figsize=(7, 4))
            wedges, texts, autotexts = ax.pie(
                sizes, labels=labels, colors=colors,
                autopct="%1.0f%%", pctdistance=0.8,
                startangle=140, wedgeprops={"edgecolor": "white", "linewidth": 1.5},
            )
            for t in texts:
                t.set_fontsize(8)
            for a in autotexts:
                a.set_fontsize(8)
                a.set_color("white")
                a.set_fontweight("bold")

            ax.set_title(
                f"Land Cover — {analysis.analysis_date.strftime('%b %Y')}",
                fontsize=11, fontweight="bold", pad=12
            )
            fig.tight_layout()

            buf = io.BytesIO()
            fig.savefig(buf, format="png", dpi=150, bbox_inches="tight")
            plt.close(fig)
            return base64.b64encode(buf.getvalue()).decode()
        except Exception as e:
            logger.error(f"Land cover chart failed: {e}")
            return None
