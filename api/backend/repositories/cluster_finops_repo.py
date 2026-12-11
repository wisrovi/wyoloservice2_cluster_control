"""Cluster FinOps and Green AI repository mixin."""

from datetime import datetime
import json
from typing import Any, Dict

from .base_repo import BaseRepository

class ClusterFinopsRepoMixin(BaseRepository):
    """Repository mixin for electrical cost modeling and carbon footprint tracking."""

    def get_finops_report(self) -> Dict[str, Any]:
        """Calculates real electricity expenditure from live NVML power and Redis study durations."""
        rate_raw = self.client.get("cluster:finops:rate_eur")
        rate_eur = float(rate_raw.decode("utf-8")) if rate_raw else 0.22

        invokers = self.list_invokers()
        active_tasks = self.list_active_tasks()

        hours_by_ip: Dict[str, float] = {}
        if hasattr(self, "list_all_studies"):
            try:
                now_dt = datetime.now()
                for st in self.list_all_studies(limit=300):
                    w_ip = str(st.get("worker_ip") or st.get("destination_node") or "")
                    if not w_ip:
                        continue
                    t_start_raw = st.get("start_time") or st.get("created_at")
                    t_end_raw = st.get("completed_at")
                    if not t_start_raw:
                        continue
                    t_start = None
                    t_end = None
                    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
                        try:
                            t_start = datetime.strptime(str(t_start_raw)[:19], fmt)
                            break
                        except ValueError:
                            continue
                    if t_end_raw:
                        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
                            try:
                                t_end = datetime.strptime(str(t_end_raw)[:19], fmt)
                                break
                            except ValueError:
                                continue
                    elif st.get("status") == "running":
                        t_end = now_dt
                    if t_start and t_end and t_end > t_start:
                        hours_by_ip[w_ip] = hours_by_ip.get(w_ip, 0.0) + ((t_end - t_start).total_seconds() / 3600.0)
            except Exception:
                pass

        total_kwh = 0.0
        total_live_watts = 0.0
        gpu_cost_breakdown = []

        for inv in invokers:
            ip = inv.get("worker_ip")
            phys = inv.get("physical", {})
            gpu_model = phys.get("gpu_model", "NVIDIA GPU")
            is_online = inv.get("status") == "online"
            power_w = float(phys.get("gpu_power_draw_w") or phys.get("gpu_power_watts") or 0.0)
            if is_online:
                total_live_watts += power_w
            real_hours = round(hours_by_ip.get(str(ip or ""), 0.0), 2)
            node_kwh = round((power_w * real_hours) / 1000.0, 3)
            node_cost = round(node_kwh * rate_eur, 3)
            total_kwh += node_kwh
            gpu_cost_breakdown.append({
                "worker_ip": ip,
                "hostname": inv.get("hostname", ip),
                "gpu_model": gpu_model,
                "power_draw_w": power_w,
                "total_hours": real_hours,
                "kwh": node_kwh,
                "total_kwh": node_kwh,
                "cost_eur": node_cost,
                "estimated_cost_eur": node_cost,
            })

        total_kwh_rounded = round(total_kwh, 3)
        estimated_eur = round(total_kwh_rounded * rate_eur, 2)
        monthly_eur = round(((total_live_watts * 24.0 * 30.0) / 1000.0) * rate_eur, 2)
        co2_kg = round(total_kwh_rounded * 0.25, 3)
        trees_eq = round(co2_kg / 21.0, 3)
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        return {
            "rate_eur_per_kwh": rate_eur,
            "currency": "EUR",
            "total_kwh": total_kwh_rounded,
            "total_energy_consumed_kwh": total_kwh_rounded,
            "estimated_cost_eur": estimated_eur,
            "total_cost_eur": estimated_eur,
            "projected_monthly_cost_eur": monthly_eur,
            "projected_monthly_eur": monthly_eur,
            "gpu_cost_breakdown": gpu_cost_breakdown,
            "carbon_kg_co2e": co2_kg,
            "trees_equivalent": trees_eq,
            "period": "Recorded Redis Studies",
            "active_tasks_tracked": len(active_tasks),
            "timestamp": now_str,
            "last_calculated": now_str,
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
        """Computes carbon emission footprints and environmental offset metrics from real FinOps data."""
        report = self.get_finops_report()
        kwh = report.get("total_energy_consumed_kwh", 0.0)
        co2_kg = round(kwh * 0.25, 3)
        trees_offset = round(co2_kg / 21.0, 3)
        breakdown = report.get("gpu_cost_breakdown") or []
        total_pwr = sum(float(b.get("power_draw_w") or 0.0) for b in breakdown) or 1.0
        by_gpu: Dict[str, float] = {}
        for b in breakdown:
            gm = str(b.get("gpu_model") or "NVIDIA GPU")
            by_gpu[gm] = by_gpu.get(gm, 0.0) + float(b.get("power_draw_w") or 0.0)
        gpu_breakdown = [
            {
                "gpu": gm,
                "gpu_model": gm,
                "power_draw_w": round(pw, 1),
                "co2_share_percent": round((pw / total_pwr) * 100.0, 1),
            }
            for gm, pw in sorted(by_gpu.items(), key=lambda x: x[1], reverse=True)
        ]

        return {
            "total_kwh": kwh,
            "estimated_kwh": kwh,
            "estimated_co2_kg": co2_kg,
            "carbon_kg_co2e": co2_kg,
            "trees_equivalent": trees_offset,
            "trees_offset_equivalent": trees_offset,
            "trees_offset_needed": trees_offset,
            "cluster_carbon_intensity": "Western Europe Grid (~250g CO2/kWh)",
            "gpu_breakdown": gpu_breakdown,
            "last_calculated": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }
