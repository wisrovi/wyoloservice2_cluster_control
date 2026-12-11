# Revisión Visual del Documento Word (`Documentacion_y_Mockups_Web.docx`)

## 1. Proceso ejecutado
1. Generación de `docs/web/Documentacion_y_Mockups_Web.docx` (`5.86 MB`) con `python-docx 1.2.0`.
2. Conversión a PDF mediante `libreoffice --headless --convert-to pdf` (`19` páginas A4).
3. Renderizado de todas las páginas a PNG (`pdftoppm -png -r 110`).
4. Inspección visual directa de páginas representativas (`page-01`, `page-02`, `page-04`, `page-07`, `page-17`, `page-19`).

## 2. Resultado de la inspección visual
- **Portada (`page-01`):** Jerarquía tipográfica clara, tabla ficha técnica con cabecera `#0F172A`, callout azul de alcance, sin encabezado/pie en primera página.
- **Índice (`page-02`):** Campo TOC automático configurado correctamente con nota de actualización F9.
- **Diagramas (`page-04`+):** Imágenes Mermaid nítidas (`arquitectura_general.png`, `arquitectura_spa.png`, `navegacion.png`, `flujos_funcionales.png`), pies de figura unidos sin quedar huérfanos.
- **Tablas (`page-07`, `page-19`):** Repetición automática de cabeceras (`w:tblHeader`), filas sin cortes (`w:cantSplit`) y sombreado alterno legible.
- **Evidencias Desktop y Móvil (`page-17`+):** Capturas reales en `1440×900` y `390×844` con proporciones intactas, numeradas de Figura 1 a Figura 23.
- **Encabezados y pies:** Presentes a partir de la página 2 con numeración dinámica `Página X de Y`.
