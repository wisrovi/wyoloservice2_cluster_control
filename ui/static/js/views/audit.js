/**
 * Audit & Security View (audit.sec)
 */

window.ViewAudit = {
  id: "audit",
  label: "Audit & Security",
  icon: "📜",
  file: "audit.sec",
  category: "security",

  logsCache: [],

  render() {
    return `
      <div class="view-header">
        <div class="view-title-group">
          <h1><span>📜</span> Cluster Security Audit & Event Trail</h1>
          <p>Cryptographic operator log of administrative actions, API logins, and hardware drain events</p>
        </div>
        <div class="view-actions">
          <input type="text" id="audit-filter-input" class="form-control" style="width: 220px; height: 32px;" placeholder="Filtrar evento, usuario o IP..." oninput="window.ViewAudit.renderFiltered()">
          <button class="btn btn-secondary btn-sm" onclick="window.ViewAudit.exportCsv()">
            <span>📥</span> Exportar CSV
          </button>
          <button class="btn btn-primary btn-sm" onclick="window.workbench.refreshCurrentView()">
            <span>🔄</span> Refresh Logs
          </button>
        </div>
      </div>

      <div class="card-section">
        <div class="card-title"><span>Immutable Security Event Trail</span></div>
        <div class="table-responsive">
          <table class="vscode-table">
            <thead>
              <tr>
                <th>Timestamp</th>
                <th>Operator</th>
                <th>Client IP</th>
                <th>Action / Event</th>
                <th>Target</th>
                <th>Status</th>
              </tr>
            </thead>
            <tbody id="audit-tbody">
              <tr><td colspan="6" style="text-align: center; color: var(--vscode-fg-muted); padding: 16px;">Loading security logs...</td></tr>
            </tbody>
          </table>
        </div>
      </div>
    `;
  },

  async load() {
    try {
      const res = await window.apiClient.getAuditLogs(100);
      this.logsCache = res.logs || res || [];
      this.renderFiltered();
    } catch (e) {
      document.getElementById("audit-tbody").innerHTML = `
        <tr><td colspan="6" style="text-align: center; color: #EF4444; padding: 16px;">Failed to load audit logs: ${escapeHtml(e.message)}</td></tr>
      `;
    }
  },

  renderFiltered() {
    const tbody = document.getElementById("audit-tbody");
    const q = (document.getElementById("audit-filter-input")?.value || "").trim().toLowerCase();
    const filtered = this.logsCache.filter(l => {
      if (!q) return true;
      const hay = `${l.timestamp || l.time || ""} ${l.user || l.operator || ""} ${l.client_ip || ""} ${l.action || l.event || ""} ${l.target || ""} ${l.details || ""} ${l.status || ""}`.toLowerCase();
      return hay.includes(q);
    });

    if (!filtered.length) {
      tbody.innerHTML = `<tr><td colspan="6" style="text-align: center; color: var(--vscode-fg-muted); padding: 16px;">No hay eventos de auditoría que coincidan con el filtro.</td></tr>`;
      return;
    }

    tbody.innerHTML = filtered.map(l => {
      const st = String(l.status || "SUCCESS").toUpperCase();
      const badgeCls = st === "FAILED" || st === "ERROR" ? "badge-red" : "badge-green";
      return `
        <tr>
          <td><code>${escapeHtml(l.timestamp || l.time || '')}</code></td>
          <td><code>${escapeHtml(l.user || l.operator || 'admin')}</code></td>
          <td><code>${escapeHtml(l.client_ip || '127.0.0.1')}</code></td>
          <td><code>${escapeHtml(l.action || l.event || '')}</code>${l.details ? `<div style="font-size: 10px; color: var(--vscode-fg-muted);">${escapeHtml(l.details)}</div>` : ''}</td>
          <td><code>${escapeHtml(l.target || 'Cluster')}</code></td>
          <td><span class="badge ${badgeCls}">${escapeHtml(st)}</span></td>
        </tr>
      `;
    }).join("");
  },

  exportCsv() {
    const rows = [["Timestamp", "Operator", "ClientIP", "Action", "Target", "Status", "Details"]];
    this.logsCache.forEach(l => {
      rows.push([
        l.timestamp || l.time || "",
        l.user || l.operator || "admin",
        l.client_ip || "127.0.0.1",
        l.action || l.event || "",
        l.target || "Cluster",
        l.status || "SUCCESS",
        (l.details || "").replace(/\r?\n/g, " "),
      ]);
    });
    const csv = rows.map(r => r.map(v => `"${String(v).replace(/"/g, '""')}"`).join(",")).join("\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `cluster_audit_${new Date().toISOString().slice(0, 10)}.csv`;
    a.click();
    URL.revokeObjectURL(url);
    if (window.workbench) window.workbench.showToast("Auditoría exportada", "Archivo CSV descargado correctamente.", "success");
  }
};
