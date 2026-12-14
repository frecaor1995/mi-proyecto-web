# Cómo actualizar Fly Oportunidades desde Fly Workforce Radar

1. El Radar entrega el paquete aprobado (`FLY-OPORTUNIDADES-WEB-*.zip`) con:
   - un CSV consolidado (una fila por requisición: `requisition_id, company, title_es/en, location, report_group, sector_code, compensation, requirements_es/en, conditions_es/en, published_date, application_url`);
   - los 6 PDF corporativos (Data Centers campo ES/EN, Data Centers profesionales ES/EN, general ES/EN).
2. En una rama nueva:
   ```
   python3 tools/fwr_import.py RUTA/AL/PAQUETE.zip --fecha AAAA-MM-DD [--detalle FLY-VACANTES-PUBLICAS-ES-EN-DEFINITIVO.csv]
   ```
   El script:
   - quita duplicados por enlace e ID;
   - clasifica puesto, zona y sector (`sector_code` DC = Data Centers y misión crítica, ADJ = alternativa afín; nunca marca como data center lo que el Radar no marcó);
   - marca NUEVA lo que no estaba y retira lo que ya no viene en el CSV;
   - copia los PDF a `/informes/` quitando nombres, teléfonos y correos de contactos (si queda alguno, ese PDF no se publica);
   - recalcula contadores y fechas; imprime el resumen.
3. Correcciones manuales en `tools/fwr-overrides.json`:
   - `status`: `person` (revisada por una persona de Fly) o `emp` (confirmada por el empleador), con su fecha. Todo lo demás queda como «Verificada por el Radar».
   - `role`, `zone`, `sector`: para corregir una clasificación automática.
4. Abrir PR → revisar la vista previa de Vercel → publicar solo con el «sí, publícalo» de Fredy.

Reglas: no se conectan las bases privadas del Radar; el CSV y las evidencias internas no se suben al repositorio (que es público); solo se publican el enlace oficial y los datos de la ficha.

## Rutas exactas

**Dónde deja el Radar los archivos (computadora de Fredy):**
`C:\Users\sirua\mi-proyecto-web\fly-workforce-radar\outputs\fwr-operacion-AAAA-MM-DD\`
- `FLY-OPORTUNIDADES-WEB-NN-VACANTES.zip` → el CSV consolidado + los 6 PDF (fuente principal).
- `FLY-VACANTES-PUBLICAS-ES-EN-DEFINITIVO.csv` → detalle (licencia, horas, overtime, per diem, viajes).
- `FLY-BITACORA-REVALIDACION.csv` → fecha/hora de revisión por requisición.
- `..\fly-partner-network\FLY-PARTNER-NETWORK-MAESTRO.xlsx` → hoja «Edición profesional», columna «Corte Houston».

**Dónde quedan en la web (repositorio `mi-proyecto-web`):**
- Vacantes: dentro de `oportunidades.html`, bloque `var JOBS = /*OPP_DATA*/[...]` (lo escribe el script; no editar a mano).
- Informes: `informes/fly-dc-campo-es.pdf`, `fly-dc-campo-en.pdf`, `fly-dc-prof-es.pdf`, `fly-dc-prof-en.pdf`, `fly-general-es.pdf`, `fly-general-en.pdf` (nombres fijos; el script los reemplaza).
- Correcciones manuales: `tools/fwr-overrides.json`.

**Comando completo de una actualización:**
```
python3 tools/fwr_import.py ZIP --fecha AAAA-MM-DD \
  --detalle FLY-VACANTES-PUBLICAS-ES-EN-DEFINITIVO.csv \
  --verificacion FLY-BITACORA-REVALIDACION.csv FLY-VACANTES-PUBLICAS-ES-EN-DEFINITIVO.csv FLY-PARTNER-NETWORK-MAESTRO.xlsx
```
Cada vacante muestra la fecha y hora (Houston) más reciente registrada para ella.


## Cambios desde el 12 de diciembre de 2026

- **Solo PDF en español.** Los tres informes (`fly-dc-campo-es.pdf`, `fly-dc-prof-es.pdf`, `fly-general-es.pdf`) ya no se copian del paquete: `tools/fwr_pdf.py` los genera a partir de las vacantes revisadas, para que el PDF diga lo mismo que la página. Necesita Playwright en la computadora: `pip install playwright` y `python -m playwright install chromium`.
- **El paquete basta con el CSV consolidado** (`FLY-VACANTES-PUBLICAS-ES-EN-AAAA-MM-DD-CONSOLIDADO.csv`); la fecha y hora de verificación sale de su columna `verified_at`.
- **Vacantes que no se publican:** poner su ID en `exclude` de `tools/fwr-overrides.json` (por ejemplo, las que ya cerraron).
- **Teléfonos de oficinas:** el importador quita automáticamente "Oficina corporativa: …" / "Corporate office: …". La gente aplica por el enlace oficial.
- **Ubicación y pago en inglés:** si el Radar mezcla español en esos campos, el importador guarda la versión en inglés (`cityEn`, `payEn`); si aparece una frase nueva, agregarla a `LOC_FIX` o `PAY_FIX` en `tools/fwr_import.py`.

Ejemplo (paquete del 11 dic):

    python tools\fwr_import.py fly-workforce-radar\outputs\fwr-conversion-empleos-2026-12-11 --fecha 2026-12-11

## Cambios del 14 dic 2026

- Paquete usado: `fwr-consolidacion-2026-12-14/FLY-OPORTUNIDADES-WEB-2026-12-14-CONSOLIDADO.zip` (95 vacantes: 80 anteriores vigentes + 15 nuevas). Salen 30: 7 vencidas, 19 con más de 30 días publicadas y 5 con ciudad sin confirmar (ver informe ejecutivo del Radar).
- El importador ahora quita también nombres y teléfonos de reclutadores ("Reclutamiento:", "Recruiting team:", "Nombre Apellido, ###-###-####") y frases repetidas. Si después de limpiar queda algún teléfono o correo, se detiene con "ALTO".
- Nuevas traducciones de ubicación y pago: "; base de movilización", "; híbrido / hybrid", "(unidad no publicada / unit not stated)".

```
python tools\fwr_import.py fly-workforce-radar\outputs\fwr-consolidacion-2026-12-14\FLY-OPORTUNIDADES-WEB-2026-12-14-CONSOLIDADO.zip --fecha 2026-12-14
```
