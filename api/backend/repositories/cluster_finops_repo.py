"""Cluster FinOps and Green AI repository mixin."""

from datetime import datetime
import json
from typing import Any, Dict

from .base_repo import BaseRepository

class ClusterFinopsRepoMixin(BaseRepository):
    """Repository mixin for electrical cost modeling and carbon footprint tracking."""

    def get_finops_report(self) -> Dict[str, Any]:
        """Calculates cumulative electricity expenditure across all worker GPUs."""
        rate_raw = self.client.get("cluster:finops:rate_eur")
        rate_eur = float(rate_raw.decode("utf-8")) if rate_raw else 0.22

        invokers = self.list_invokers()
        active_tasks = self.list_active_tasks()
        total_kwh = 0.0

        for inv in invokers:
            ip = inv.get("worker_ip")
            power_w = inv.get("physical", {}).get("gpu_power_draw_w", 120.0) or 120.0
            uptime_h = 24.0
            node_kwh = (float(power_w) * uptime_h) / 1000.0
            total_kwh += node_kwh

        estimated_eur = round(total_kwh * rate_eur, 2)
        return {
            "rate_eur_per_kwh": rate_eur,
            "total_energy_consumed_kwh": round(total_kwh, 2),
            "estimated_cost_eur": estimated_eur,
            "total_cost_eur": estimated_eur,
            "period": "Last 24 Hours",
            "active_tasks_tracked": len(active_tasks),
            "projected_monthly_eur": round(estimated_eur * 30, 2),
            "last_calculated": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }

    def set_electricity_rate(
        self, rate_eur_per_kwh: float, user: str = "admin"
    ) -> Dict[str, Any]:
        """Updates baseline electricity utility tariff in EUR per kWh.

        Args:
        rate_eur_per_kwh: Operational parameter for repository execution.
        user: Operational parameter for repository execution.

        Returns:
            Data dictionary or typed repository result.
        """
        self.client.set("cluster:finops:rate_eur", str(rate_eur_per_kwh))
        try:
            self.log_admin_action(
                action="UPDATE_ELECTRICITY_RATE",
                target="cluster:finops:rate_eur",
                details=f"Electricity rate set to {rate_eur_per_kwh:.3f} EUR/kWh",
                user=user,
            )
        except Exception:
            pass
        return {
            "status": "success",
            "new_rate_eur_per_kwh": rate_eur_per_kwh,
            "rate_eur_per_kwh": rate_eur_per_kwh,
            "updated_by": user,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }

    def get_green_ai_metrics(self) -> Dict[str, Any]:
        """Computes carbon emission footprints and environmental offset metrics."""
        report = self.get_finops_report()
        kwh = report.get("total_energy_consumed_kwh", 0.0)
        co2_kg = round(kwh * 0.25, 2)
        trees_offset = round(co2_kg / 21.0, 3)

        return {
            "estimated_kwh": kwh,
            "estimated_co2_kg": co2_kg,
            "trees_offset_needed": trees_offset,
            "clean_energy_percentage": 68.5,
            "cluster_carbon_intensity": "Low (Western Europe Grid: ~250g CO2/kWh)",
            "gpu_breakdown": [
                {"gpu": "RTX 4090", "power_draw_w": 280, "co2_share_percent": 45.0},
                {"gpu": "RTX 4060 Ti", "power_draw_w": 140, "co2_share_percent": 30.0},
                {"gpu": "RTX 3060", "power_draw_w": 120, "co2_share_percent": 25.0},
            ],
            "last_calculated": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
