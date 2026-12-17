# Documentación Técnica y Funcional — NeuralForge Cluster Control (`wyoloservice2_cluster_control` v3.3.2)

**Fecha de generación:** 2026-12-11  
**Versión de la aplicación analizada:** `v3.3.2` (`ui/frontend/__init__.py`, `api/backend/__init__.py`)  
**Alcance:** Interfaz Web SPA (`ui/static/`), Servidor Estático/Proxy (`ui/server.py`, `ui/proxy_helper.py`) y Contrato de Integración con la API FastAPI (`api/backend/`).

---

## 1. Introducción

### 1.1. Descripción del proyecto
**NeuralForge Cluster Control** (`wyoloservice2_cluster_control`) es la consola de administración centralizada, telemetría en vivo, gobierno de nodos GPU y despacho de entrenamientos del ecosistema distribuido `train_service2`.

### 1.2. Objetivo y alcance
Este documento reconstruye mediante ingeniería inversa e inspección dinámica en navegador la arquitectura real de la interfaz web, sus módulos funcionales, su flujo de navegación, sus contratos HTTP/SSE y su comportamiento responsive, respaldado por capturas reales y validación de endpoints en vivo.

### 1.3. Audiencia
- Arquitectos de software y desarrolladores frontend/backend que mantengan o amplíen `wyoloservice2_cluster_control`.
- Ingenieros MLOps y administradores de clúster que operen nodos Celery/GPU/Kubernetes.
- Equipos de QA y auditoría técnica.

---

## 2. Visión General

### 2.1. Propósito de la aplicación
Desacoplar la operación y observabilidad del clúster de entrenamiento YOLO/RT-DETR de la línea de comandos, ofreciendo un panel web unificado para:
- Supervisar en tiempo real nodos físicos/K8s, GPUs (NVML), colas Celery y cargas activas.
- Configurar límites dinámicos de hardware (`MAX_GPU %`, RAM, CPU cores, `/dev/shm`) y políticas diurnas/nocturnas.
- Pausar, reanudar, drenar, diagnosticar o reiniciar nodos invoker.
- Lanzar entrenamientos con validación previa de datasets y recomendación inteligente de nodo.
- Auditar estudios históricos, curvas Optuna, almacenamiento Samba/MinIO, FinOps/Green AI y seguridad.

### 2.2. Actores identificados
| Actor | Descripción | Mecanismo de acceso |
|---|---|---|
| **Operador / Administrador** | Único rol autenticado (`role: "admin"` en `api.js:131`). Gestiona nodos, trabajos, colas, políticas, FinOps y credenciales. | Login con usuario/contraseña contra `POST /api/v1/auth/login` (JWT Bearer). |

---

## 3. Stack Tecnológico e Inventario Técnico

> **Nota de fidelidad tecnológica:** La interfaz web de `wyoloservice2_cluster_control` **no utiliza React, TypeScript ni bundlers (Vite/Webpack)**. Está implementada como una **Single-Page Application (SPA) en Vanilla JavaScript (ES6+), HTML5 y CSS3**, servida por un servidor HTTP ligero en Python (`ThreadingHTTPServer`) con proxy inverso hacia FastAPI.

| Elemento | Tecnología real | Evidencia |
|---|---|---|
| **Framework Frontend** | SPA Vanilla JS (ES6+ Classes & Object Modules), sin React | `ui/static/index.html`, `ui/static/js/app.js`, `ui/static/js/views/*.js` |
| **Lenguaje** | JavaScript ES6+ (Frontend) / Python 3.10 (Servidor UI y API) | `ui/static/js/*.js`, `ui/server.py`, `api/backend/*.py` |
| **Build Tool** | Ninguno (carga directa de `<script>` con cache-busting `?v=3.3.2`) | `ui/static/index.html:274-286` |
| **Servidor Web / Proxy** | Python `ThreadingHTTPServer` + `urllib.request` proxy | `ui/server.py:24-153`, `ui/proxy_helper.py:61-107` |
| **Orquestación Startup UI** | `wpipe==2.4.0`, `pydantic==2.6.4`, `requests==2.31.0` | `ui/requirements.txt`, `ui/pipelines.py`, `ui/main.py` |
| **Routing** | Hash-based routing (`#overview`, `#nodes`, etc.) + `history.replaceState` | `ui/static/js/app.js:54-57,125-130,374-384` |
| **Gestión de Estado** | Estado en instancia singleton `window.workbench` + `localStorage` | `ui/static/js/app.js:6-46`, `ui/static/js/api.js:30-58` |
| **Estilos y Tema** | CSS3 puro con Custom Properties (`:root` / `[data-theme="light"]`) | `ui/static/css/workbench.css:6-60,1265-1280` |
| **Tipografías** | `Inter` (UI) y `JetBrains Mono` (código/métricas) vía Google Fonts | `ui/static/index.html:10`, `workbench.css:7-8` |
| **Comunicación HTTP / SSE** | `fetch()` nativo (`ClusterApiClient`) + `EventSource` SSE | `ui/static/js/api.js:60-121,473-477`, `app.js:799-828` |
| **Autenticación** | JWT Bearer almacenado en `localStorage` (`neuralforge_auth_token`) | `ui/static/js/api.js:8-9,67-70` |
| **Testing** | `pytest` en contenedor Docker `python:3.10-slim` (`run_tests.sh`, `coverage.sh`) | `tests/ui/`, `tests/api/`, `run_tests.sh` |
| **Despliegue** | Docker & Docker Compose (`cluster_admin_ui :8501`, `cluster_admin_api :8001`) | `docker-compose.yml`, `ui/Dockerfile`, `api/Dockerfile` |

---

## 4. Arquitectura General y de la SPA

### 4.1. Arquitectura de contenedores y red
1. El navegador accede a `http://<host>:8501` servido por `ui/server.py` (`WorkbenchHttpHandler`).
2. `ui/server.py` sirve los archivos estáticos de `ui/static/`, expone `/health` (`GET`/`HEAD`), genera dinámicamente `/config.js` (`build_runtime_config_js`) y reenvía cualquier `/api/*` hacia `CLUSTER_API_URL` (`http://cluster_admin_api:8001`).
3. En desarrollo local/expuesto, `window.__CLUSTER_CONFIG__.apiUrl` resuelve directamente `http://<host>:8001` (o `:30001` cuando el puerto UI es NodePort `:30851`).
4. El backend FastAPI (`api/backend/app.py`) expone 9 routers REST + SSE `/api/v1/cluster/stream`, ejecutando llamadas síncronas a `ClusterRepository` en threadpool (`def`) para no bloquear el event loop.

![Arquitectura General](diagramas/arquitectura_general.png)

### 4.2. Arquitectura interna de la SPA (`ui/static/`)
- **Shell HTML (`ui/static/index.html`):** define la estructura fija:
  - Sidebar izquierdo (`#app-sidebar`) con marca, navegación agrupada (`#tabs-container`) y tarjeta de estado inferior.
  - Cabecera superior (`56px`) con menú móvil, breadcrumbs, barra Command Palette (`Ctrl+K`), acciones (`Quick Launch`, `Logs`, `Tema`, `Wallboard`, `Atajos`, `Usuario`, `Logout`).
  - Viewport principal (`#views-container`) donde se montan los 11 paneles `<div id="view-pane-{id}" class="view-pane">`.
  - Drawer inferior colapsable (`#part-panel`) con 4 pestañas (`PROBLEMAS`, `OUTPUT`, `CONSOLA`, `TERMINAL`).
  - Barra de estado inferior (`part-statusbar`) con latencia, SSE, Redis y Watchdog.
  - Modales globales: `#safety-guard-modal`, `#shortcuts-modal`, `#palette-overlay`, `#auth-overlay`.
- **Controlador central (`VSCodeWorkbench` en `app.js`):** orquesta inicialización, autenticación, cambio de vista, telemetría SSE + polling, paleta de comandos, atajos y logs.
- **Cliente REST (`ClusterApiClient` en `api.js`):** encapsula `fetch()`, cabeceras `Authorization: Bearer`, manejo de `401` (reabre `#auth-overlay`) y formato de errores `422`.
- **11 Módulos de vista (`ui/static/js/views/*.js`):** cada vista expone un objeto global `window.View<Nombre>` con `render()` (retorna template HTML) y `load()` (consulta API y actualiza el DOM).

![Arquitectura SPA](diagramas/arquitectura_spa.png)

---

## 5. Gestión de Estado, Ciclo de Vida y Navegación

### 5.1. Gestión del estado
| Ubicación | Qué almacena | Quién lo modifica | Quién lo consume |
|---|---|---|---|
| `localStorage` | `neuralforge_auth_token`, `neuralforge_auth_user`, `nf_theme` | `ClusterApiClient` (`api.js`), `VSCodeWorkbench.toggleTheme()` | `api.js` (headers JWT), `app.js` (identidad/tema) |
| `window.workbench` | `activeViewId`, `openTabs`, `cachedInvokers`, `cachedActiveTasks`, `cachedQueuedTasks`, `logEntries`, `activeBottomTab`, `wallboardMode`, `panelCollapsed`, `_telemetryInFlight` | `VSCodeWorkbench` (`fetchLiveTelemetryData`, `switchView`, `logTerminal`) | `renderTabs()`, `filterCommandPalette()`, `overview.js` |
| Estado local por vista | `invokersData`/`viewMode` (`nodes.js`), `queuedData`/`queuedPage` (`overview.js`, `tasks.js`), `historyData` (`history.js`), `logsCache` (`audit.js`) | Métodos de filtro/paginación de cada vista | Tablas y tarjetas de la propia vista |

### 5.2. Sincronización en tiempo real (SSE + Polling)
Al autenticarse, `startBackgroundTelemetry()` inicia:
1. **`EventSource` SSE** (`GET /api/v1/cluster/stream?token=<jwt>`): actualiza `#sidebar-gpus-count`, `#sidebar-invokers-count`, `#dep-redis`, `#dep-watchdog` y `#dep-sse` (`SSE: Live`).
2. **Polling cada 10s** con guarda `_telemetryInFlight`: invoca en paralelo `Promise.allSettled([getInvokers(), getActiveTasks(), getQueuedTasks(), getOverview(), getHealth()])` y actualiza los badges de navegación sin solapar peticiones.

### 5.3. Rutas y navegación (`#hash`)
| Ruta Hash | Módulo / Objeto | Acceso | Descripción |
|---|---|---|---|
| `#overview` | `window.ViewOverview` | Protegido (JWT) | Operations Hub: KPIs, Topología, Alertas, Trabajos activos/cola, Salud |
| `#dispatch` | `window.ViewDispatch` | Protegido (JWT) | Smart Launcher YOLO, Pre-flight Dataset, ETA, Smart Recommend, Política Día/Noche |
| `#tasks` | `window.ViewTasks` | Protegido (JWT) | Trabajos activos, Logs/Dozzle/K8s, Colas Celery, Sweeps Optuna, Cuarentena DLQ |
| `#nodes` | `window.ViewNodes` | Protegido (JWT) | Nodos & GPUs (Tabla/Bento Cards), Límites, Pausa, Drain, Procs, Diag, Restart |
| `#storage` | `window.ViewStorage` | Protegido (JWT) | Volúmenes Samba/MinIO, Datasets disponibles, Validador, Sync de imágenes |
| `#benchmarks` | `window.ViewBenchmarks` | Protegido (JWT) | Leaderboard de rendimiento GPU calculado desde estudios completados en Redis |
| `#finops` | `window.ViewFinops` | Protegido (JWT) | FinOps (kWh, EUR), Tarifa eléctrica configurable y Green AI (CO2e) |
| `#capabilities` | `window.ViewCapabilities` | Protegido (JWT) | Catálogo de 8 módulos I+D y matriz hardware dinámica desde invokers |
| `#audit` | `window.ViewAudit` | Protegido (JWT) | Registro cronológico de auditoría, filtro en vivo y exportación CSV |
| `#history` | `window.ViewHistory` | Protegido (JWT) | Historial, Inspector (Reproducibilidad/Diagnóstico/Logs), Curvas Optuna, Comparador, Exportador |
| `#settings` | `window.ViewSettings` | Protegido (JWT) | Cuotas globales, Support Bundle, Scheduler, Housekeeping, K8s Purge, Smoke Test, Webhooks, Contraseña |

![Navegación SPA](diagramas/navegacion.png)

---

## 6. Integraciones API y Contratos

Todas las llamadas (salvo `/health` y `/api/v1/auth/login`) envían `Authorization: Bearer <token>`. En caso de `HTTP 401`, `ClusterApiClient.request()` limpia el token y abre `#auth-overlay`.

| Grupo | Endpoints principales | Método(s) | Consumidor(es) |
|---|---|---|---|
| **Auth** | `/api/v1/auth/login`, `/me`, `/change-password` | `POST`, `GET` | `app.js`, `settings.js` |
| **Cluster** | `/api/v1/cluster/overview`, `/health`, `/topology`, `/stream` | `GET` | `app.js`, `overview.js` |
| **Analytics** | `/api/v1/cluster/gpu-benchmarks`, `/recommend-node`, `/estimate-duration`, `/finops`, `/finops/rate`, `/green-ai`, `/capabilities` | `GET`, `POST` | `benchmarks.js`, `dispatch.js`, `finops.js`, `capabilities.js` |
| **Storage & Images** | `/api/v1/cluster/storage/inspect`, `/datasets/available`, `/datasets/inspect`, `/datasets/validate`, `/images/status`, `/images/broadcast-pull` | `GET`, `POST` | `storage.js`, `dispatch.js`, `app.js` |
| **Governance** | `/api/v1/cluster/scheduler/policy`, `/scheduler/apply-policy`, `/housekeeping/preview`, `/housekeeping/purge`, `/support-bundle`, `/webhook`, `/webhook/test`, `/webhook/test-rich`, `/watchdog/check-and-alert`, `/audit/logs`, `/k8s/purge-stale-pods`, `/smoke-test` | `GET`, `POST` | `settings.js`, `dispatch.js`, `audit.js` |
| **Invokers** | `/api/v1/invokers`, `/{ip}`, `/{ip}/limits`, `/batch-limits`, `/{ip}/pause`, `/{ip}/drain`, `/{ip}/processes`, `/{ip}/kill-process/{pid}`, `/{ip}/prune-docker`, `/{ip}/diagnose`, `/{ip}/restart-service` | `GET`, `PUT`, `POST` | `nodes.js`, `settings.js`, `dispatch.js`, `capabilities.js` |
| **Tasks & Queues** | `/api/v1/tasks/active`, `/history`, `/quick-launch`, `/{id}/cancel`, `/{id}/logs`, `/{id}/diagnostics`, `/{id}/reproducibility`, `/{id}/metrics`, `/{id}/k8s-events`, `/compare`, `/queues`, `/queues/{id}/promote`, `/queues/{id}/reassign`, `/queues/{id}`, `/queues/batch-delete`, `/sweeps`, `/sweeps/{id}/cancel`, `/quarantine`, `/quarantine/{id}/retry`, `/quarantine/{id}` | `GET`, `POST`, `DELETE` | `overview.js`, `dispatch.js`, `tasks.js`, `history.js` |

---

## 7. Flujos Funcionales y Casos de Uso

### Flujos principales reconstruidos
![Flujos Funcionales](diagramas/flujos_funcionales.png)

| ID | Caso de uso | Actor | Precondición | Flujo principal resumido |
|---|---|---|---|---|
| **CU-01** | Autenticación y arranque | Operador | API `:8001` online | Login en `#auth-overlay` -> JWT en `localStorage` -> carga `#overview` + SSE + polling 10s. |
| **CU-02** | Despacho inteligente de entrenamiento | Operador | ≥1 nodo o cola destino | En `#dispatch`: elegir tarea/modelo -> `Pre-Flight Check` dataset -> `Recommend Best Node` -> `Dispatch Workload` -> `POST /tasks/quick-launch`. |
| **CU-03** | Gobierno de nodo GPU | Operador | Nodo listado en `#nodes` | Ajustar límites (`PUT /limits`), pausar temporal/hasta hora/perpetuo (`POST /pause`), drenar (`POST /drain`), inspeccionar PIDs (`GET /processes`), diagnosticar (`GET /diagnose`). |
| **CU-04** | Gestión de colas y DLQ | Operador | Tareas en Celery/DLQ | En `#tasks`: filtrar cola -> promover a `gpus_high`, reasignar o cancelar en lote; en DLQ reintentar o purgar. |
| **CU-05** | Análisis histórico y Optuna | Operador | Estudios en Redis | En `#history`: abrir modal detalles (`reproducibility`, `diagnostics`, `logs`), graficar curvas por trial, comparar head-to-head y exportar MD/JSON. |
| **CU-06** | Mantenimiento y alertas | Operador | Sesión admin | En `#settings`: guardar webhook y probar envío, ejecutar watchdog scan, purgar Redis (`PURGE` en Safety Guard), purgar pods K8s o descargar Support Bundle. |

---

## 8. Catálogo de Interfaces y Evidencias Visuales

### 8.1. Sistema de diseño y Responsive
- **Tema Dark (por defecto):** fondo `#080B11`, sidebar/header `#0D1320`, tarjetas `#111827`, acento `#3B82F6`.
- **Tema Light (`[data-theme="light"]`):** fondo `#F1F5F9`, superficies `#FFFFFF`, texto `#1E293B`.
- **Breakpoints (`ui/static/css/workbench.css`):** `1400px`, `1200px`, `900px`. En `390×844` el sidebar se colapsa en drawer deslizante (`#mobile-menu-btn`) y la verificación real mostró `scrollWidth === 390` (sin desbordamiento horizontal).

### 8.2. Capturas reales obtenidas con Chrome DevTools / Browser Automation
| Evidencia | Resolución | Ruta |
|---|---|---|
| Login Overlay | `1440×900` | [login_desktop.png](evidencias/desktop/login_desktop.png) |
| Operations Hub | `1440×900` | [overview_desktop.png](evidencias/desktop/overview_desktop.png) |
| Nodos & GPUs (Tabla) | `1440×900` | [nodes_desktop.png](evidencias/desktop/nodes_desktop.png) |
| Lanzar Entrenamiento | `1440×900` | [dispatch_desktop.png](evidencias/desktop/dispatch_desktop.png) |
| Gestión de Trabajos | `1440×900` | [tasks_desktop.png](evidencias/desktop/tasks_desktop.png) |
| Historial de Estudios | `1440×900` | [history_desktop.png](evidencias/desktop/history_desktop.png) |
| Almacenamiento y Datasets | `1440×900` | [storage_desktop.png](evidencias/desktop/storage_desktop.png) |
| GPU Benchmarks | `1440×900` | [benchmarks_desktop.png](evidencias/desktop/benchmarks_desktop.png) |
| FinOps & Energía | `1440×900` | [finops_desktop.png](evidencias/desktop/finops_desktop.png) |
| Capacidades I+D | `1440×900` | [capabilities_desktop.png](evidencias/desktop/capabilities_desktop.png) |
| Auditoría & Seguridad | `1440×900` | [audit_desktop.png](evidencias/desktop/audit_desktop.png) |
| Ajustes del Sistema | `1440×900` | [settings_desktop.png](evidencias/desktop/settings_desktop.png) |
| Command Palette (`Ctrl+K`) | `1440×900` | [command_palette.png](evidencias/interacciones/command_palette.png) |
| Nodos Bento Cards | `1440×900` | [nodes_bento_cards.png](evidencias/interacciones/nodes_bento_cards.png) |
| Modal Detalles de Estudio | `1440×900` | [study_details_modal.png](evidencias/interacciones/study_details_modal.png) |
| Tema Claro (Light Theme) | `1440×900` | [light_theme_overview.png](evidencias/interacciones/light_theme_overview.png) |
| Operations Hub Móvil | `390×844` | [overview_mobile.png](evidencias/mobile/overview_mobile.png) |
| Menú Drawer Móvil | `390×844` | [menu_navegacion_mobile.png](evidencias/mobile/menu_navegacion_mobile.png) |
| Nodos Móvil | `390×844` | [nodes_mobile.png](evidencias/mobile/nodes_mobile.png) |

---

## 9. Ejecución y Despliegue

### 9.1. Requisitos e infraestructura
- Docker y Docker Compose v2.
- Acceso de red al nodo `CONTROL_HOST` (Redis `:23437`, Samba `:23449`, MinIO `:23439`).

### 9.2. Comandos identificados
```bash
# Levantar stack completo (API :8001 + UI :8501)
cd wyoloservice2_cluster_control
docker compose up -d --build --force-recreate --remove-orphans

# Ejecutar tests unitarios y cobertura dentro de Docker (python:3.10-slim)
./run_tests.sh
./coverage.sh
```

---

## 10. Calidad, Seguridad y Limitaciones Observadas

### 10.1. Testing y cobertura verificada
- **Unitarios (`./run_tests.sh`):** `23` tests en `tests/api/` y `8` tests en `tests/ui/` (`31/31` pasando).
- **E2E en vivo:** `44` comprobaciones de lectura/diagnóstico y `5` pruebas mutantes reversibles ejecutadas en navegador real con `0` fallos.

### 10.2. Seguridad observable
- Autenticación JWT (`HS256`, expiración 24h) con hash de contraseña en Redis (`cluster:auth:users`).
- Rate limiter deslizante en `/api/v1/auth/login` (10 intentos / 60s por IP).
- Confirmación de 2 pasos (`Safety Guard`) en frontend para acciones destructivas (`PURGE`, `PULL`).

### 10.3. Limitaciones y observaciones técnicas
- **Almacenamiento sin mount local:** cuando `cluster_admin_api` no tiene montado el volumen Samba en `/home/yolo/shared` ni `/mnt/datasets`, reporta estado TCP/HTTP real y `0.0 GB` (en lugar de simular capacidades).
- **Auditoría `client_ip`:** `log_admin_action()` en `system_audit_repo.py` no persiste la IP real del cliente en todos los eventos, por lo que `audit.js` muestra `127.0.0.1` por defecto.
- **Acciones destructivas en producción:** `quick-launch`, `broadcast-pull`, `drain` con evicción, `purge-stale-pods` y `housekeeping/purge` están cubiertas en tests unitarios con mocks y requieren confirmación explícita antes de ejecutarse sobre nodos productivos.

---

## 11. Conclusiones

La interfaz web de `wyoloservice2_cluster_control` (`v3.3.2`) presenta una arquitectura **SPA Vanilla JS modular** desacoplada, sin dependencias de build en tiempo de ejecución, respaldada por un proxy Python y una API FastAPI concurrente. Toda la navegación, telemetría SSE/polling, diseño responsive (`1440×900` y `390×844`) y contratos de datos han sido verificados contra el código fuente y mediante ejecución real en navegador.
