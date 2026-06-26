import asyncio
import time
from typing import Dict, Tuple

class AntiSpamModule:
    def __init__(self, rate_limit_sec: float = 1.0):
        self.rate_limit_sec = rate_limit_sec
        self._ip_cache: Dict[str, float] = {}

    def is_allowed(self, ip_address: str) -> bool:
        if not ip_address or not ip_address.strip():
            return False
            
        current_time = time.time()
        last_request_time = self._ip_cache.get(ip_address, 0.0)
        
        if current_time - last_request_time < self.rate_limit_sec:
            return False
            
        self._ip_cache[ip_address] = current_time
        return True

    async def cleanup_loop(self, interval_sec: float = 60.0) -> None:
        while True:
            await asyncio.sleep(interval_sec)
            current_time = time.time()
            
            # Атомарная очистка старых записей для предотвращения утечки RAM
            self._ip_cache = {
                ip: t for ip, t in self._ip_cache.items() 
                if current_time - t < self.rate_limit_sec
            }
