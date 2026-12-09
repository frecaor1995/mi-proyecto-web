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
