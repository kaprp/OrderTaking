import asyncio
from typing import List, Tuple, Type
import database as db

async def init_application_tables(database_instance: db.Database) -> bool:
    users_columns: List[Tuple[str, Type, bool]] = [
        ("id", int, False),
        ("chat_id", int, False),
        ("username", str, False),
        ("fullname", str, False),
        ("role", str, False),
        ("number", str, True),
        ("geo", str, True),
        ("phone_hash", str, False)
    ]

    history_columns: List[Tuple[str, Type, bool]] = [
        ("id", int, False),
        ("user_id", int, False),
        ("action", str, False),
        ("timestamp", str, False)
    ]

    orders_columns: List[Tuple[str, Type, bool]] = [
        ("id", int, False),
        ("user_id", int, False),
        ("status", str, False),
        ("total_price", float, False),
        ("delivery_address", str, True),
        ("created_at", str, False)
    ]

    order_items_columns: List[Tuple[str, Type, bool]] = [
        ("id", int, False),
        ("order_id", int, False),
        ("product_id", int, False),
        ("quantity", int, False),
        ("price_at_purchase", float, False)
    ]

    products_columns: List[Tuple[str, Type, bool]] = [
        ("id", int, False),
        ("title", str, False),
        ("quantity", int, False),
        ("description", str, False),
        ("media_url", str, False),
        ("price", float, False),
        ("price_delivery", float, False),
        ("discount", float, False)
    ]

    success = True
    
    if not await database_instance.create_table("users", users_columns, 0):
        success = False
    if not await database_instance.create_table("clients_history", history_columns, 0):
        success = False
    if not await database_instance.create_table("orders", orders_columns, 0):
        success = False
    if not await database_instance.create_table("order_items", order_items_columns, 0):
        success = False
    if not await database_instance.create_table("products", products_columns, 0):
        success = False

    return success
