import asyncio
import os
import sys
from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.redis import RedisStorage
import redis.asyncio as aioredis

import Storage.database as db
import Balancing.BalanceModule as bm
import Balancing.DistributedLocks as dl
import Execution.ExecutionShield as es
import Execution.CartHandlers as ch
import Execution.ProductCache as pc

async def main():
    test_db_host = "127.0.0.1"
    test_db_user = "postgres"
    test_db_pass = "secure_password"
    test_db_name = "order_bot_db"
    
    # 32-байтный base64 ключ для Fernet (AES-256)
    test_crypto_key = "gAAAAABlX4g2R8X_PLACEHOLDER_KEY_DO_NOT_USE_IN_PROD="
    
    # В продакшене токен должен считываться строго из os.getenv
    bot_token = "123456789:ABCdefGhIJKlmNoPQRsTUVwxyZ"
    redis_url = "redis://127.0.0.1:6379/0"

    balancer = bm.BalanceModule(limit_cpu=90.0, limit_ram=95.0)
    asyncio.create_task(balancer.collect_metrics())

    app_db = db.Database(dbname=test_db_name, reserve=10, secret_key=test_crypto_key)
    app_db.set_host(test_db_host)
    
    if not await app_db.open(user=test_db_user, passwd=test_db_pass):
        sys.exit("Фатальная ошибка: Не удалось подключиться к PostgreSQL")

    try:
        redis_client = aioredis.from_url(redis_url, decode_responses=True)
        await redis_client.ping()
    except Exception:
        sys.exit("Фатальная ошибка: Не удалось подключиться к Redis")

    locks_manager = dl.DistributedLocks(redis_client=redis_client, ttl_ms=5000)
    product_stock = pc.ProductCache(db_instance=app_db)
    await product_stock.warm_cache()
    asyncio.create_task(product_stock.sync_loop(interval_sec=3600.0))

    bot = Bot(token=bot_token)
    
    # Распределенное хранилище состояний FSM в Redis для поддержки Stateless
    fsm_storage = RedisStorage(redis=redis_client)
    dp = Dispatcher(storage=fsm_storage)

    shield = es.ExecutionShieldMiddleware(
        allowed_commands={"/start", "/help", "/catalog"},
        allowed_keywords={"Магазин", "Корзина", "Личный кабинет", "Оформить заказ"}
    )
    dp.update.middleware(shield)

    cart_module = ch.CartHandlers(
        db_instance=app_db, 
        lock_instance=locks_manager, 
        cache_instance=product_stock
    )
    dp.include_router(ch.router)

    # Интеграция хэндлеров с экземпляром cart_module для доступа к инфраструктуре
    ch.router.callback_query.bind_filter(lambda cb: {"cart_module": cart_module})

    try:
        # В режиме Balancing запуск идет строго через Webhooks, для тестов используем Polling
        await dp.start_polling(bot)
    finally:
        await bot.session.close()
        await app_db.close()
        await redis_client.close()

if __name__ == "__main__":
    asyncio.run(main())
