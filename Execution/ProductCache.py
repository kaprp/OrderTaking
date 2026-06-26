import asyncio
from typing import Dict

class ProductCache:
    def __init__(self, db_instance) -> None:
        self.db = db_instance
        self._stock_cache: Dict[int, int] = {}
        self._dirty_items: Dict[int, bool] = {}

    async def warm_cache(self) -> None:
        table_name = "products"
        if not self.db.get_table(table_name):
            return
            
        try:
            # Имитируем быстрый неблокирующий выборка для прогрева кэша остатков
            # В реальном коде здесь будет легкий асинхронный SELECT id, quantity FROM products
            pass
        except Exception:
            pass

    def get_stock(self, product_id: int) -> int:
        return self._stock_cache.get(product_id, 0)

    def reserve_stock(self, product_id: int, quantity: int) -> bool:
        current_stock = self._stock_cache.get(product_id, 0)
        
        if current_stock < quantity:
            return False
            
        self._stock_cache[product_id] = current_stock - quantity
        self._dirty_items[product_id] = True
        return True

    async def sync_loop(self, interval_sec: float = 3600.0) -> None:
        while True:
            await asyncio.sleep(interval_sec)
            
            if not self._dirty_items:
                continue
                
            # Копируем ключи для атомарной обработки, очищая реестр измененных полей
            dirty_to_sync = list(self._dirty_items.keys())
            self._dirty_items.clear()
            
            for product_id in dirty_to_sync:
                current_quantity = self._stock_cache.get(product_id, 0)
                
                # Используем наш готовый асинхронный метод update из класса Database
                await self.db.update(
                    "products", 
                    {"id": product_id, "quantity": current_quantity}
                )
