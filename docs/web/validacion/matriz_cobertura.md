# Matriz de Cobertura y Análisis — `wyoloservice2_cluster_control` (`v3.3.2`)

| Área | Analizada | Verificada en vivo | Evidencia | Observaciones |
|---|---|---|---|---|
| **Arquitectura Frontend (SPA Vanilla JS)** | Sí | Sí | `ui/static/index.html`, `app.js`, `api.js` | No usa React ni bundler; arquitectura modular ES6+ con 11 vistas. |
| **Componentes / Módulos de Vista (11)** | Sí | Sí | `ui/static/js/views/*.js` + 12 capturas desktop | Todas las vistas cargan con `ok: true` y `0` errores JS. |
| **Estado y Ciclo de Vida** | Sí | Sí | `app.js` (`VSCodeWorkbench`) + `localStorage` | Polling cada 10s con guarda `_telemetryInFlight` + SSE en vivo. |
| **Routing (`#hash`)** | Sí | Sí | `app.js` + `diagramas/navegacion.png` | 11 rutas hash verificadas con `switchView()`. |
| **APIs REST & SSE** | Sí | Sí | `api.js` + `44` sondas `200 OK` + `5` mutaciones reversibles | Contratos validados contra FastAPI `:8001` y Redis real. |
| **Autenticación JWT** | Sí | Sí | `login_desktop.png`, `auth_router.py` | Login JWT, `401` auto-redirect a `#auth-overlay` y `logout()` limpio. |
| **Interfaces & Interacciones** | Sí | Sí | `command_palette.png`, `nodes_bento_cards.png`, `study_details_modal.png`, `light_theme_overview.png` | Modales, tema claro/oscuro, Bento Cards y Command Palette probados. |
| **Responsive (`1440×900` y `390×844`)** | Sí | Sí | `overview_mobile.png`, `menu_navegacion_mobile.png`, `nodes_mobile.png` | `scrollWidth === 390` en móvil, drawer funcional sin desbordamiento. |
| **Tests Unitarios Docker** | Sí | Sí | `./run_tests.sh`, `./coverage.sh` | `23/23` API + `8/8` UI pasando en `python:3.10-slim`. |
