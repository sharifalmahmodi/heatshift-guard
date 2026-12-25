"""Supervisor reports: self-contained HTML (English + Arabic RTL), JSON, CSV.

The Arabic sheet is written for a site supervisor, not an engineer: when work
starts/stops, how much rest and water, and the stop rule — large type, works
offline on a phone, printable for the site board.
"""
from __future__ import annotations

import csv
import html
import io
import json

DISCLAIMER_EN = ("Screening estimate only. WBGT is estimated from temperature/humidity "
                 "(+ optional wind), not measured with a WBGT instrument. Follow your "
                 "site heat-stress programme, local law, and stop work for any worker "
                 "with symptoms regardless of this plan.")
DISCLAIMER_AR = ("تقدير فحص أولي فقط. يُقدَّر مؤشر WBGT من الحرارة والرطوبة وليس قياسًا "
                 "بجهاز WBGT. التزم بخطة موقعك والقانون المحلي، وأوقف العمل لأي عامل "
                 "تظهر عليه أعراض مهما قال هذا الجدول.")


def _hh(h):
    return f"{int(h):02d}:{int(round((h - int(h)) * 60)):02d}"


def plan_to_csv(plan):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["hour", "work_fraction", "work_minutes", "wbgt_eff_upper_c", "reason"])
    for s in plan["slots"]:
        w.writerow([s["hour"], s["work_fraction"], s["work_minutes"], s["wbgt_eff_c"], s["reason"]])
    return buf.getvalue()


def render_html(plan, meta):
    slots = plan["slots"]
    max_wbgt = max((s["wbgt_eff_c"] or 0) for s in slots) or 1
    bars = ""
    for s in slots:
        wbgt = s["wbgt_eff_c"] or 0
        height = max(4, int(120 * wbgt / max(max_wbgt, 35)))
        color = "#b3261e" if s["work_fraction"] == 0 else ("#e07b00" if s["work_fraction"] < 0.75 else "#137333")
        bars += (f'<div class="bar-wrap"><div class="bar" style="height:{height}px;background:{color}">'
                 f'</div><div class="bar-h">{s["hour"]:02d}</div>'
                 f'<div class="bar-v">{wbgt:.0f}°</div></div>')
    rows_en = "".join(
        f'<tr><td>{s["hour"]:02d}:00</td><td>{s["wbgt_eff_c"] if s["wbgt_eff_c"] is not None else "—"}</td>'
        f'<td>{int(s["work_minutes"])} min work / {60 - int(s["work_minutes"])} min rest</td>'
        f'<td>{html.escape(s["reason"])}</td></tr>' for s in slots)
    rows_ar = "".join(
        f'<tr><td dir="ltr">{s["hour"]:02d}:00</td><td>{s["wbgt_eff_c"] if s["wbgt_eff_c"] is not None else "—"}</td>'
        f'<td>{int(s["work_minutes"])} دقيقة عمل / {60 - int(s["work_minutes"])} راحة</td></tr>' for s in slots)
    stop = ", ".join(f"{h:02d}:00" for h in plan["stop_work_hours"]) or "—"
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>HeatShift plan — {html.escape(str(meta.get('site','site')))} {html.escape(str(meta.get('date','')))}</title>
<style>
body{{font-family:system-ui,-apple-system,'Segoe UI',Roboto,'Noto Sans Arabic',sans-serif;margin:0;background:#faf7f2;color:#1c1a17}}
main{{max-width:960px;margin:0 auto;padding:24px}}
h1{{font-size:28px;margin:0 0 4px}} .sub{{color:#5f5748;margin-bottom:20px}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:12px;margin:16px 0}}
.card{{background:#fff;border:1px solid #e3d9c8;border-radius:14px;padding:16px}}
.card .v{{font-size:34px;font-weight:700}} .card .l{{color:#5f5748;font-size:14px}}
.chart{{display:flex;align-items:flex-end;gap:6px;background:#fff;border:1px solid #e3d9c8;border-radius:14px;padding:16px;overflow-x:auto}}
.bar-wrap{{text-align:center;min-width:44px}} .bar{{border-radius:6px 6px 0 0;margin:0 auto;width:34px}}
.bar-h{{font-size:12px;color:#5f5748}} .bar-v{{font-size:12px;font-weight:600}}
table{{width:100%;border-collapse:collapse;background:#fff;border:1px solid #e3d9c8;border-radius:14px;overflow:hidden}}
td,th{{padding:10px 12px;border-bottom:1px solid #eee4d3;text-align:left}}
section.ar{{direction:rtl;text-align:right;background:#fff8ec;border:1px solid #e3d9c8;border-radius:14px;padding:20px;margin-top:28px}}
section.ar td,section.ar th{{text-align:right}} section.ar h2{{font-size:30px;margin:0 0 8px}}
.big{{font-size:22px;font-weight:700}} .warn{{background:#fdecea;border:1px solid #f0b8b3;border-radius:12px;padding:14px;margin-top:20px}}
</style></head><body><main>
<h1>HeatShift — safe shift plan</h1>
<div class="sub">{html.escape(str(meta.get('site','')))} · {html.escape(str(meta.get('date','')))} ·
workload: {plan['workload']} · {'acclimatized' if plan['acclimatized'] else 'unacclimatized'} ·
jurisdiction: {plan['jurisdiction']} · planned on WBGT {plan['bound_used']} bound + clothing {plan['clothing_adjustment_c']}°C</div>
<div class="cards">
<div class="card"><div class="v" dir="ltr">{' + '.join(_hh(b['start_hour'])+'–'+_hh(b['end_hour']) for b in plan.get('blocks',[{'start_hour':plan['start_hour'],'end_hour':plan['end_hour']}]))}</div><div class="l">recommended span{' (split shift)' if len(plan.get('blocks',[]))>1 else ''}</div></div>
<div class="card"><div class="v">{int(plan['work_minutes'])} min</div><div class="l">productive work inside span</div></div>
<div class="card"><div class="v">{plan['peak_wbgt_eff_c']}°C</div><div class="l">peak effective WBGT (upper bound)</div></div>
<div class="card"><div class="v">{plan['hydration_litres_per_worker']} L</div><div class="l">water per worker (planning)</div></div>
</div>
<div class="chart">{bars}</div>
<p><strong>Stop-work hours inside span:</strong> {stop}</p>
{f'<p><strong>Model fingerprint (sha256):</strong> <span dir="ltr">{html.escape(str(meta["model_sha256"])[:16])}…</span></p>' if meta.get('model_sha256') else ''}
<p><strong>Presence:</strong> {plan.get('presence_minutes','—')} min · <strong>work density:</strong> {plan.get('work_density','—')}</p>
{''.join(f'<div class="warn">{html.escape(w)}</div>' for w in plan.get('warnings',[]))}
<table><tr><th>Hour</th><th>WBGT eff. upper (°C)</th><th>Allocation</th><th>Reason</th></tr>{rows_en}</table>

<section class="ar" lang="ar" dir="rtl">
<h2>جدول العمل الآمن في الحر</h2>
<p class="big">الدوام المقترح: <span dir="ltr">{' + '.join(_hh(b['start_hour'])+' – '+_hh(b['end_hour']) for b in plan.get('blocks',[{'start_hour':plan['start_hour'],'end_hour':plan['end_hour']}]))}</span>{' (دوام منقسم)' if len(plan.get('blocks',[]))>1 else ''}</p>
<p class="big">عمل فعلي: {int(plan['work_minutes'])} دقيقة · راحة: {int(plan['rest_minutes'])} دقيقة ·
ماء لكل عامل: {plan['hydration_litres_per_worker']} لتر</p>
<p>ساعات إيقاف العمل داخل الدوام: <span dir="ltr">{stop}</span></p>
<table><tr><th>الساعة</th><th>WBGT الأعلى تقديرًا</th><th>العمل والراحة</th></tr>{rows_ar}</table>
<p>{DISCLAIMER_AR}</p>
</section>
<div class="warn">{DISCLAIMER_EN}</div>
</main></body></html>"""


def audit_record(plan, meta, inputs_sha256, model_sha256=None):
    if model_sha256 is None:
        from .model import load_model
        model_sha256 = load_model()["sha256"]
    return {
        "tool": "heatshift-guard",
        "meta": meta,
        "inputs_sha256": inputs_sha256,
        "model_sha256": model_sha256,
        "plan": plan,
        "disclaimer": DISCLAIMER_EN,
    }
