import asyncio
from typing import Dict, Any

class BalanceModule:
    def __init__(self, limit_cpu: float = 90.0, limit_ram: float = 95.0):
        self.limit_cpu = limit_cpu
        self.limit_ram = limit_ram
        self.current_score = 0.0
        self.is_overloaded = False
        self._cached_metrics: Dict[str, Any] = {
            "cpu_percent": 0.0,
            "ram_percent": 0.0,
            "disk_iowait": 0.0,
            "score": 0.0,
            "status": "OK"
        }

    async def collect_metrics(self) -> None:
        cpu_total_before = 0.0
        cpu_idle_before = 0.0
        
        try:
            with open("/proc/stat", "r") as f:
                fields = f.readline().split()[1:]
                cpu_idle_before = float(fields[3])
                cpu_total_before = sum(float(x) for x in fields)
        except Exception:
            pass

        while True:
            cpu_percent = 0.0
            ram_percent = 0.0
            disk_iowait = 0.0

            try:
                with open("/proc/stat", "r") as f:
                    fields = f.readline().split()[1:]
                    cpu_idle_now = float(fields[3])
                    cpu_iowait_now = float(fields[4])
                    cpu_total_now = sum(float(x) for x in fields)

                total_diff = cpu_total_now - cpu_total_before
                if total_diff > 0:
                    cpu_percent = (1.0 - (cpu_idle_now - cpu_idle_before) / total_diff) * 100.0
                    disk_iowait = (cpu_iowait_now / cpu_total_now) * 100.0

                cpu_idle_before = cpu_idle_now
                cpu_total_before = cpu_total_now
            except Exception:
                pass

            try:
                mem_total = 0.0
                mem_available = 0.0
                with open("/proc/meminfo", "r") as f:
                    for line in f:
                        if "MemTotal" in line:
                            mem_total = float(line.split()[1])
                        elif "MemAvailable" in line:
                            mem_available = float(line.split()[1])
                            break
                if mem_total > 0:
                    ram_percent = ((mem_total - mem_available) / mem_total) * 100.0
            except Exception:
                pass

            score = (cpu_percent * 0.5) + (ram_percent * 0.3) + (disk_iowait * 0.2)
            
            # Экспоненциальное сглаживание коэффициентом 0.3 для предотвращения Flapping-эффекта
            self.current_score = (self.current_score * 0.7) + (score * 0.3)
            
            self.is_overloaded = (cpu_percent > self.limit_cpu) or (ram_percent > self.limit_ram)

            self._cached_metrics = {
                "cpu_percent": round(cpu_percent, 2),
                "ram_percent": round(ram_percent, 2),
                "disk_iowait": round(disk_iowait, 2),
                "score": round(self.current_score, 2),
                "status": "OVERLOAD" if self.is_overloaded else "OK"
            }

            await asyncio.sleep(1.0)

    def get_load_score(self) -> Dict[str, Any]:
        return self._cached_metrics
