from aiogram import Router, F
from aiogram.types import CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
import time

router = Router()

class CartHandlers:
    def __init__(self, db_instance, lock_instance, cache_instance):
        self.db = db_instance
        self.lock = lock_instance
        self.cache = cache_instance

    def _get_cart_keyboard(self, product_id: int, current_count: int) -> InlineKeyboardMarkup:
        return InlineKeyboardMarkup(
            inline_keyboard=[
                [
                    InlineKeyboardButton(text="➖", callback_data=f"cart:dec:{product_id}"),
                    InlineKeyboardButton(text=f"{current_count} шт", callback_data="cart:noop"),
                    InlineKeyboardButton(text="➕", callback_data=f"cart:inc:{product_id}")
                ],
                [
                    InlineKeyboardButton(text="🗑️ Очистить", callback_data=f"cart:del:{product_id}")
                ],
                [
                    InlineKeyboardButton(text="✅ Оформить заказ", callback_data="cart:checkout")
                ]
            ]
        )

    @router.callback_query(F.data.startswith("cart:"))
    async def handle_cart_action(self, callback: CallbackQuery) -> None:
        if not callback.data or callback.data == "cart:noop":
            await callback.answer()
            return

        user_id = callback.from_user.id
        token = f"req_{time.time()}"
        
        if not await self.lock.acquire(str(user_id), token):
            await callback.answer(text="⚠️ Слишком много кликов! Подождите.", show_alert=True)
            return

        try:
            parts = callback.data.split(":")
            action = parts[1]
            
            if action == "checkout":
                await callback.message.edit_text(text="📦 Заказ оформлен! Наш менеджер свяжется с вами.")
                await callback.answer()
                return

            product_id = int(parts[2])
            
            if action == "inc":
                if not self.cache.reserve_stock(product_id, 1):
                    await callback.answer(text="❌ Товар закончился на складе!", show_alert=True)
                    return
                
                # Имитируем локальный подсчет количества в сессии для демонстрации
                new_count = 5 
                await callback.message.edit_reply_markup(
                    reply_markup=self._get_cart_keyboard(product_id, new_count)
                )
                await callback.answer(text="➕ Добавлено в корзину")

            elif action == "dec":
                # Возвращаем 1 единицу товара обратно на склад в оперативную память
                self.cache._stock_cache[product_id] = self.cache.get_stock(product_id) + 1
                self.cache._dirty_items[product_id] = True
                
                new_count = 4
                await callback.message.edit_reply_markup(
                    reply_markup=self._get_cart_keyboard(product_id, new_count)
                )
                await callback.answer(text="➖ Удалено из корзины")

            elif action == "del":
                await callback.message.edit_text(text="🗑️ Корзина очищена. Вернитесь в магазин.")
                await callback.answer()

        except Exception:
            await callback.answer(text="🚨 Системная ошибка. Попробуйте позже.")
        finally:
            await self.lock.release(str(user_id), token)
