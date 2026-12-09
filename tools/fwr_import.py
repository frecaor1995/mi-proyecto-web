#!/usr/bin/env python3
"""Actualiza /oportunidades desde el paquete aprobado de Fly Workforce Radar.

Uso:  python3 tools/fwr_import.py RUTA_AL_PAQUETE(.zip o carpeta) [--fecha AAAA-MM-DD] [--detalle FLY-VACANTES-PUBLICAS-ES-EN-DEFINITIVO.csv]

--verificacion ARCHIVO [ARCHIVO...] (opcional): registros de revisión del Radar (FLY-BITACORA-REVALIDACION.csv,
  FLY-VACANTES-PUBLICAS-ES-EN-DEFINITIVO.csv, FLY-PARTNER-NETWORK-MAESTRO.xlsx). Toma la fecha y hora más reciente
  registrada para cada requisición. Si una vacante no aparece en ningún registro, se usa la fecha del paquete.
--detalle (opcional): CSV detallado del Radar (columnas eid, lic_*, cert, hours, ot_*, pd_*, lod_*, travel_*).
Completa licencia y condiciones (horas extra, per diem, alojamiento, viajes) de las vacantes que coincidan por ID.

El paquete trae un CSV (FLY-OPORTUNIDADES-WEB-*.csv) y los PDF corporativos.
El script:
  1. Lee el CSV aprobado (una fila por requisición) y quita duplicados por enlace e ID.
  2. Clasifica puesto, zona y sector (con correcciones manuales en tools/fwr-overrides.json).
  3. Marca como NUEVA lo que no estaba antes y retira lo que ya no viene en el CSV.
  4. Copia los PDF a /informes/ quitando nombres, teléfonos y correos de contactos.
  5. Reescribe los datos dentro de oportunidades.html y muestra un resumen.
Nunca publica: después hay que abrir un PR y esperar el "sí, publícalo".
"""
import csv, io, json, re, sys, zipfile, os, datetime, collections
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HTML = os.path.join(ROOT, "oportunidades.html")
OUT_PDF = os.path.join(ROOT, "informes")
OVR = json.load(open(os.path.join(ROOT, "tools", "fwr-overrides.json"), encoding="utf-8"))

# Nombres fijos de los informes en la web: (clave, idioma) -> patrón del archivo del Radar
REPORTS = [
    ("dc-campo", "es", r"DATA-CENTERS-PERSONAL-CAMPO-ES", "F"),
    ("dc-campo", "en", r"DATA-CENTERS-PERSONAL-CAMPO-EN", "F"),
    ("dc-prof", "es", r"DATA-CENTERS-PROFESIONALES-ES", "P"),
    ("dc-prof", "en", r"DATA-CENTERS-PROFESIONALES-EN", "P"),
    ("general", "es", r"OPORTUNIDADES-LABORALES-ES", "ALL"),
    ("general", "en", r"JOB-OPPORTUNITIES-EN", "ALL"),
]

def role_of(t):
    t = t.lower()
    if re.search(r"hse|safety", t): return "hse"
    if re.search(r"qa/qc|quality", t): return "qaqc"
    if "estimator" in t: return "estimacion"
    if re.search(r"commissioning|testing", t) and "project manager" not in t: return "commissioning"
    if re.search(r"project manager|project executive|program manager|training coordinator", t): return "gestion"
    if "engineer" in t and "technician" not in t: return "ingenieria"
    if re.search(r"superintendent|foreman", t): return "supervision"
    if re.search(r"apprentice|helper|entry level", t): return "aprendiz"
    if re.search(r"technician|field service|site readiness", t): return "tecnico"
    if re.search(r"journeyman|licensed electrician|electrician", t): return "journeyman"
    return "tecnico"

def zone_of(loc):
    first = re.split(r"[/;]| y otras| o |, tx| texas", loc.lower())[0]
    for z, pat in [("houston", r"houston|katy|texas city|pasadena|baytown|sugar land|the woodlands"),
                   ("dfw", r"dallas|fort worth|irving|allen|lewisville|red oak|midlothian|arlington|plano|frisco"),
                   ("austin", r"austin|bastrop|san marcos|round rock|taylor"),
                   ("amarillo", r"amarillo")]:
        if re.search(pat, first): return z
    if re.search(r"\b(nd|mo)\b|ee\. ?uu|hybrid|híbrido|remoto|remote", loc.lower()): return "fuera"
    return "otras"

def sector_of(r, role):
    if r["sector_code"] == "DC": return "dc"
    if r["sector_code"] == "ADJ": return "afin"
    t = (r["title_en"] + " " + r["company"]).lower()
    if re.search(r"solar|energy|power plus|generator|battery|storage", t) and "starlink" not in t: return "energia"
    return "comercial"

def load_package(path):
    files = {}
    if zipfile.is_zipfile(path):
        z = zipfile.ZipFile(path)
        for n in z.namelist(): files[os.path.basename(n)] = z.read(n)
    else:
        for n in os.listdir(path): files[n] = open(os.path.join(path, n), "rb").read()
    return files

PAT = re.compile(rb"\((Canal de contrataci\\363n|Hiring contact): ((?:[^()\\]|\\.)*)\) Tj")
def redact(data):
    import pypdf
    r = pypdf.PdfReader(io.BytesIO(data)); w = pypdf.PdfWriter(clone_from=r); n = 0
    for pg in w.pages:
        c = pg.get_contents(); d = c.get_data()
        def sub(m):
            nonlocal n
            if re.search(rb"no publicados|not published", m.group(2)): return m.group(0)
            n += 1
            es = m.group(1).startswith(b"Canal")
            return b"(" + m.group(1) + b": " + (b"formulario oficial individual de la empresa" if es else b"individual official company form") + b") Tj"
        d2 = PAT.sub(sub, d)
        if d2 != d: c.set_data(d2); pg.replace_contents(c)
    w.add_metadata({"/Author": "Fly Electric Solutions LLC"})
    out = io.BytesIO(); w.write(out); out = out.getvalue()
    text = b"".join(p.get_contents().get_data() for p in pypdf.PdfReader(io.BytesIO(out)).pages)
    leak = re.findall(rb"\d{3}-\d{3}-\d{4}|[\w.]+@[\w-]+\.(?:com|org|net)", text)
    return out, n, leak

def main():
    pkg = sys.argv[1]
    fecha = sys.argv[sys.argv.index("--fecha") + 1] if "--fecha" in sys.argv else None
    files = load_package(pkg)
    csvname = [n for n in files if n.lower().endswith(".csv")][0]
    rows = list(csv.DictReader(io.StringIO(files[csvname].decode("utf-8-sig"))))
    if not fecha:
        m = re.search(r"(\d{4}-\d{2}-\d{2})", " ".join(files)); fecha = m.group(1) if m else datetime.date.today().isoformat()
    html = open(HTML, encoding="utf-8").read()
    m = re.search(r"/\*OPP_DATA\*/(\[.*?\n\]);", html, re.S)
    # "Nueva" = no estaba en la versión publicada (rama main); si no hay git, se compara con el archivo actual.
    import subprocess
    try:
        pub_html = subprocess.run(["git", "-C", ROOT, "show", "origin/main:oportunidades.html"], capture_output=True, text=True, check=True).stdout
        old = {j["id"]: j for j in json.loads(re.search(r"/\*OPP_DATA\*/(\[.*?\n\]);", pub_html, re.S).group(1))}
    except Exception:
        old = {j["id"]: j for j in json.loads(m.group(1))}
    det = {}
    if "--detalle" in sys.argv:
        det = {r["eid"].strip(): r for r in csv.DictReader(open(sys.argv[sys.argv.index("--detalle") + 1], encoding="utf-8-sig"))}
    ver = {}
    if "--verificacion" in sys.argv:
        i = sys.argv.index("--verificacion") + 1
        while i < len(sys.argv) and not sys.argv[i].startswith("--"):
            f = sys.argv[i]; i += 1
            if f.lower().endswith(".xlsx"):
                import openpyxl
                wb = openpyxl.load_workbook(f, read_only=True, data_only=True)
                if "Edición profesional" in wb.sheetnames:
                    for r in list(wb["Edición profesional"].iter_rows(values_only=True))[3:]:
                        if r[0] and r[17]: ver.setdefault(str(r[0]).strip(), []).append(str(r[17]).strip())
            else:
                for r in csv.DictReader(open(f, encoding="utf-8-sig")):
                    rid = (r.get("ID") or r.get("eid") or "").strip()
                    ts = (r.get("Hora Houston") or r.get("checked") or "").strip()
                    if rid and ts and not (r.get("Dictamen", "").lower().startswith("excluida")): ver.setdefault(rid, []).append(ts)
    NP = ("no publicado", "not published", "")
    def pub(v): return v and v.strip().lower() not in NP and not v.strip().lower().startswith("no publicado")
    seen_url, seen_id, jobs, dups = set(), set(), [], []
    for r in rows:
        rid, url = r["requisition_id"].strip(), r["application_url"].strip()
        if not url or url in seen_url or rid in seen_id: dups.append(rid); continue
        seen_url.add(url); seen_id.add(rid)
        role = OVR["role"].get(rid) or role_of(r["title_en"])
        st = OVR["status"].get(rid, {})
        j = {
            "id": rid, "grp": r["report_group"], "role": role,
            "zone": OVR["zone"].get(rid) or zone_of(r["location"]),
            "sector": OVR["sector"].get(rid) or sector_of(r, role),
            "status": st.get("status", "radar"),
            "new": rid not in old,
            "verified": st.get("date") or (max(ver[rid]) if rid in ver else fecha), "checked": max(ver[rid]) if rid in ver else fecha,
            "title": {"es": r["title_es"].strip(), "en": r["title_en"].strip()},
            "company": r["company"].strip(), "city": r["location"].strip(),
            "req": {"es": r["requirements_es"].strip(), "en": r["requirements_en"].strip()},
            "pay": r["compensation"].strip() or None,
            "cond": {"es": r["conditions_es"].strip(), "en": r["conditions_en"].strip()} if (r["conditions_es"].strip() or r["conditions_en"].strip()) else None,
            "posted": r["published_date"].strip() or None,
            "url": url,
        }
        d = det.get(rid)
        if d:
            if pub(d.get("lic_es")): j["lic"] = {"es": d["lic_es"].strip(), "en": d["lic_en"].strip()}
            if not j["cond"]:
                es, en = [], []
                for k, le, ln in (("hours", "Horas por semana", "Hours per week"), ("ot", "Horas extra", "Overtime"), ("pd", "Per diem", "Per diem"), ("lod", "Alojamiento", "Lodging"), ("travel", "Viajes", "Travel")):
                    ve = d.get(k + "_es", d.get(k, "")); vn = d.get(k + "_en", d.get(k, ""))
                    if pub(ve): es.append(f"{le}: {ve.strip()}"); en.append(f"{ln}: {vn.strip()}")
                if es: j["cond"] = {"es": " · ".join(es), "en": " · ".join(en)}
        jobs.append(j)
    order = {"houston": 0, "dfw": 1, "austin": 2, "amarillo": 3, "otras": 4, "fuera": 5}
    jobs.sort(key=lambda j: (order[j["zone"]], j["company"]))
    retired = [o for k, o in old.items() if k not in seen_id]
    # PDFs
    os.makedirs(OUT_PDF, exist_ok=True); reps = []
    counts = {"F": sum(j["grp"] == "F" for j in jobs), "P": sum(j["grp"] == "P" for j in jobs), "ALL": len(jobs)}
    for key, lang, pat, grp in REPORTS:
        src = [n for n in files if re.search(pat, n) and n.lower().endswith(".pdf")]
        if not src: print("FALTA PDF:", pat); continue
        data, n, leak = redact(files[src[0]])
        if leak: print("NO SE PUBLICA", src[0], "quedan contactos:", leak[:3]); continue
        out = f"fly-{key}-{lang}.pdf"
        open(os.path.join(OUT_PDF, out), "wb").write(data)
        reps.append({"key": key, "lang": lang, "file": "/informes/" + out, "count": counts[grp], "date": fecha, "redacted": n})
    block = json.dumps(jobs, ensure_ascii=False, indent=0)
    html = html[:m.start(1)] + block + html[m.end(1):]
    html = re.sub(r'var UPDATED = "[^"]*";', f'var UPDATED = "{fecha}";', html)
    html = re.sub(r"var REPORTS = /\*REP_DATA\*/\[.*?\];", "var REPORTS = /*REP_DATA*/" + json.dumps([{k: v for k, v in r.items() if k != "redacted"} for r in reps], ensure_ascii=False) + ";", html, flags=re.S)
    open(HTML, "w", encoding="utf-8").write(html)
    C = collections.Counter
    if ver: print("Fecha individual de verificación en", sum(1 for j in jobs if j["id"] in ver), "de", len(jobs), "vacantes")
    if det: print("Detalle aplicado a", sum(1 for j in jobs if j["id"] in det), "vacantes")
    print(f"Vacantes publicadas: {len(jobs)} (nuevas {sum(j['new'] for j in jobs)}, retiradas {len(retired)}, duplicados quitados {len(dups)})")
    print("Retiradas:", [f"{o['company']} · {o['title']['es']} · {o['id']}" for o in retired])
    for f in ("grp", "role", "zone", "sector", "status"): print(f, dict(C(j[f] for j in jobs)))
    for r in reps: print("PDF", r["file"], r["count"], "contactos quitados:", r["redacted"])

if __name__ == "__main__":
    main()
