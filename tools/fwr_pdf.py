#!/usr/bin/env python3
"""Genera los informes PDF en español de /oportunidades a partir de las vacantes ya revisadas.

Lo llama tools/fwr_import.py. Así el PDF dice exactamente lo mismo que la página:
sin vacantes cerradas, sin teléfonos de oficinas y con los textos corregidos.
Necesita Playwright:  pip install playwright  y  python -m playwright install chromium
"""
import base64, html, os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
TITLES = {
    "dc-campo": ("Data Centers · Personal de campo", "Oportunidades de campo en data centers y trabajos eléctricos afines."),
    "dc-prof": ("Data Centers · Profesionales", "Oportunidades profesionales y especializadas."),
    "general": ("Fly Oportunidades Laborales", "Todas las requisiciones del inventario."),
}
ROLE = {"aprendiz": "Aprendiz", "journeyman": "Journeyman", "supervision": "Foreman / Superintendente",
        "tecnico": "Técnico especializado", "commissioning": "Commissioning", "ingenieria": "Ingeniería",
        "gestion": "Gestión de proyectos", "estimacion": "Estimación", "hse": "HSE", "qaqc": "QA/QC"}
SECTOR = {"dc": "Data Centers / infraestructura crítica", "afin": "Alternativa eléctrica afín",
          "comercial": "Empleo eléctrico general", "energia": "Energía"}
ZONE = {"houston": "Área de Houston", "dfw": "Dallas–Fort Worth", "austin": "Área de Austin",
        "amarillo": "Amarillo", "otras": "Otras zonas de Texas", "fuera": "Fuera de Texas o itinerante"}
STATUS = {"radar": "Comprobada en el portal oficial por Fly Workforce Radar el",
          "person": "Revisada por una persona el", "emp": "Confirmada por el empleador el"}

def fecha(d):
    y, m, dd = d[:10].split("-")
    s = f"{int(dd)} {MESES[int(m) - 1]} {y}"
    t = re.search(r"T(\d{2}):(\d{2})", d)
    if t:
        h, mi = int(t.group(1)), t.group(2)
        s += f", {(h % 12) or 12}:{mi} {'a. m.' if h < 12 else 'p. m.'} (Houston)"
    return s

e = html.escape

def card(j):
    rows = [("Requisitos", j["req"]["es"] or "Por confirmar con el empleador")]
    if j.get("lic"): rows.append(("Licencia", j["lic"]["es"]))
    rows.append(("Pago publicado", j.get("pay") or "No publicado"))
    if j.get("cond") and j["cond"]["es"]: rows.append(("Condiciones", j["cond"]["es"]))
    dl = "".join(f"<dt>{k}</dt><dd>{e(v)}</dd>" for k, v in rows)
    return (f'<div class="job"><div class="tag">{ROLE.get(j["role"], "")} · {SECTOR.get(j["sector"], "")}'
            f'{" · <b>NUEVA</b>" if j.get("new") else ""}</div>'
            f'<h3>{e(j["title"]["es"])}</h3><div class="co">{e(j["company"])} · {e(j["city"])} · ID {e(j["id"])}</div>'
            f'<dl>{dl}</dl><div class="ft"><span>{STATUS.get(j["status"], "Revisada el")} {fecha(j["verified"])}</span>'
            f'<a href="{e(j["url"])}">Ver y aplicar en la fuente oficial ↗</a></div></div>')

def build(key, jobs, edicion, out):
    from playwright.sync_api import sync_playwright
    title, sub = TITLES[key]
    if key == "general":
        groups = [(ZONE[z], [j for j in jobs if j["zone"] == z]) for z in ZONE]
    else:
        groups = [("Data Centers y misión crítica", [j for j in jobs if j["sector"] == "dc"]),
                  ("Alternativas eléctricas afines", [j for j in jobs if j["sector"] != "dc"])]
    body = "".join(f'<h2>{g} <small>{len(js)}</small></h2>' + "".join(card(j) for j in js) for g, js in groups if js)
    logo = base64.b64encode(open(os.path.join(ROOT, "logo-houston.png"), "rb").read()).decode()
    doc = f"""<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><style>
@page{{size:Letter;margin:0.95in 0.6in 0.7in}}
body{{font-family:Helvetica,Arial,sans-serif;color:#1b1a17;font-size:9.6pt;margin:0}}
h1{{font-size:24pt;margin:0 0 4px}} .lead{{color:#555;margin:0 0 4px}} .note{{font-size:8.5pt;color:#555;border-left:3px solid #b88a3f;padding:6px 10px;background:#f7f3ea;margin:10px 0 6px}}
h2{{font-size:13pt;margin:18px 0 8px;padding-bottom:4px;border-bottom:2px solid #b88a3f;break-after:avoid}} h2 small{{color:#b88a3f}}
.job{{border:1px solid #ddd;border-radius:6px;padding:9px 12px;margin:0 0 8px;break-inside:avoid}}
.tag{{font-size:7.5pt;text-transform:uppercase;letter-spacing:.04em;color:#795519}} .tag b{{color:#c0392b}}
h3{{font-size:11pt;margin:3px 0 1px}} .co{{font-size:8.5pt;color:#444;margin-bottom:5px}}
dl{{display:grid;grid-template-columns:95px 1fr;gap:2px 8px;margin:0;font-size:8.5pt}} dt{{color:#795519;font-weight:bold}} dd{{margin:0}}
.ft{{display:flex;justify-content:space-between;gap:10px;margin-top:6px;font-size:7.8pt;color:#666}} .ft a{{color:#795519;font-weight:bold;white-space:nowrap}}
</style></head><body>
<h1>{title}</h1><p class="lead">{sub} <b>{len(jobs)}</b> vacantes · Edición del {fecha(edicion)}</p>
<div class="note">Cada ficha y su enlace de postulación se comprobaron en el portal oficial de la empresa. Fly Electric Solutions LLC
no es agencia de empleo, no cobra nada y no tramita visas ni permisos de trabajo: se aplica directo con la empresa.</div>
{body}</body></html>"""
    head = f"""<div style="width:100%;margin:0;padding:0;-webkit-print-color-adjust:exact"><div style="background:#1b1a17;height:52px;display:flex;align-items:center;padding:0 0.6in;gap:12px;margin-top:-1px">
<img src="data:image/png;base64,{logo}" style="height:44px;width:44px;border-radius:50%"><span style="color:#fff;font:bold 11px Helvetica,Arial;letter-spacing:.06em">FLY ELECTRIC SOLUTIONS LLC</span></div>
<div style="background:#b88a3f;height:2px"></div></div>"""
    foot = f"""<div style="width:100%;font:8px Helvetica,Arial;color:#666;padding:0 0.6in;display:flex;justify-content:space-between">
<span>{fecha(edicion).upper()} / HOUSTON, TEXAS · flyelectricsolution.com/oportunidades</span><span><span class="pageNumber"></span> / <span class="totalPages"></span></span></div>"""
    with sync_playwright() as p:
        b = p.chromium.launch(); pg = b.new_page()
        pg.set_content(doc, wait_until="load")
        pg.pdf(path=out, format="Letter", print_background=True, display_header_footer=True,
               header_template=head, footer_template=foot,
               margin={"top": "0.95in", "bottom": "0.7in", "left": "0.6in", "right": "0.6in"})
        b.close()
