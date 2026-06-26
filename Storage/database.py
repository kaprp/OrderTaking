from typing import Tuple, Type, List, Dict
import sqlalchemy as async_sql
from sqlalchemy.ext.asyncio import create_async_engine, AsyncEngine 
from cryptography.fernet import Fernet

class Limits:
    @staticmethod
    def is_uint16(val: int) -> bool:
        if not isinstance(val, int) or val is None:
            return False
        return 0 <= val <= 65535


class Database:
    def __init__(self, dbname: str, reserve: int, secret_key: str):
        self.dbname = dbname
        self.reserve = reserve
        self.engine: AsyncEngine | None = None
        self.meta = async_sql.MetaData()  
        self._host = None  
        self.tables: Dict[str, async_sql.Table] = {}
        self.hash_cache: Dict[str, bool] = {}
        self.encrypted_fields: Dict[str, List[str]] = {}
        self.cipher = Fernet(secret_key.encode())

    def set_host(self, host: str) -> bool: 
        if host and host.strip():
            self._host = host
            return True        
        return False
    
    def _encrypt(self, value: str) -> str:
        if not value:
            return value
        return self.cipher.encrypt(value.encode()).decode()

    def _decrypt(self, value: str) -> str:
        if not value:
            return value
        try:
            return self.cipher.decrypt(value.encode()).decode()
        except Exception:
            return value

    async def open(self, user: str, passwd: str) -> bool:
        if self._host is not None and user and passwd and self.engine is None:
            connection_string = f"postgresql+asyncpg://{user}:{passwd}@{self._host}/{self.dbname}"
            self.engine = create_async_engine(connection_string) 
            return True
        return False

    async def close(self) -> bool:
        if self.engine is not None:
            await self.engine.dispose()
            self.engine = None
            return True
        return False

    def get_table(self, table_name: str) -> async_sql.Table | None:
        return self.tables.get(table_name)

    def has_hash(self, crypto_hash: str) -> bool:
        return crypto_hash in self.hash_cache

    async def create_table(self, table_name: str, columns: List[Tuple[str, Type, bool]], primary_key_indx: int) -> bool:
        type_mapping = {
            int: async_sql.Integer,
            str: async_sql.String,
            bool: async_sql.Boolean,
            float: async_sql.Float
        }
        
        sqlalchemy_columns = []
        enc_list = []

        for index, (col_name, py_type, is_encrypted) in enumerate(columns):
            is_pk = (index == primary_key_indx)
            
            if is_encrypted:
                sql_type = async_sql.String
                enc_list.append(col_name)
            elif py_type is int and ("id" in col_name.lower()):
                sql_type = async_sql.BigInteger
            else:
                sql_type = type_mapping.get(py_type, async_sql.String)
            
            sqlalchemy_columns.append(
                async_sql.Column(col_name, sql_type, primary_key=is_pk)
            )

        if self.engine is None:
            raise RuntimeError("База данных не открыта. Сначала вызовите метод open().")

        try:
            table = async_sql.Table(
                table_name,
                self.meta,
                *sqlalchemy_columns,
                keep_existing=True
            )

            async with self.engine.begin() as conn:
                await conn.run_sync(self.meta.create_all, tables=[table])
            
            self.tables[table_name] = table
            if enc_list:
                self.encrypted_fields[table_name] = enc_list
            return True
            
        except Exception:
            return False

    async def create_all(self) -> bool:
        if self.engine is None:
            raise RuntimeError("База данных не открыта. Сначала вызовите метод open().")
        try:
            async with self.engine.begin() as conn:
                await conn.run_sync(self.meta.create_all)
            return True
        except Exception:
            return False
        
    async def add(self, table_name: str, values: dict) -> bool:
        if self.engine is None:
            raise RuntimeError("База данных не открыта. Сначала вызовите метод open().")
        
        if not bool(self.tables):
            raise RuntimeError("База данных пуста. Сначала добавьте хотя бы одну таблицу через метод create_table() и метод create_all().")
        
        table_obj = self.tables.get(table_name)
        if table_obj is None:
            raise RuntimeError(f"Выбранная таблица '{table_name}' не найдена. Проверьте правильность имени.")
            
        try:
            pk_columns = list(table_obj.primary_key.columns)
            if pk_columns:
                pk_name = pk_columns[0].name
                pk_value = values.get(pk_name)
                
                if pk_value is not None:
                    check_query = async_sql.select(1).select_from(table_obj).where(table_obj.c[pk_name] == pk_value).limit(1)
                    
                    async with self.engine.connect() as conn:
                        result = await conn.execute(check_query)
                        if result.scalar() is not None:
                            return False

            processed_values = values.copy()
            enc_fields = self.encrypted_fields.get(table_name, [])
            for field in enc_fields:
                if field in processed_values and isinstance(processed_values[field], str):
                    processed_values[field] = self._encrypt(processed_values[field])

            insert_query = async_sql.insert(table_obj).values(**processed_values)
            
            async with self.engine.begin() as conn:
                await conn.execute(insert_query)
                
            for k, v in processed_values.items():
                if "hash" in k.lower() and isinstance(v, str):
                    self.hash_cache[v] = True
                    
            return True
            
        except Exception:
            return False

    async def update(self, table_name: str, values: dict) -> bool:
        if self.engine is None:
            raise RuntimeError("База данных не открыта. Сначала вызовите метод open().")
        
        if not bool(self.tables):
            raise RuntimeError("База данных пуста. Сначала добавьте хотя бы одну таблицу через метод create_table() и метод create_all().")
        
        table_obj = self.tables.get(table_name)
        if table_obj is None:
            raise RuntimeError(f"Выбранная таблица '{table_name}' не найдена. Проверьте правильность имени.")
            
        try:
            pk_columns = list(table_obj.primary_key.columns)
            if not pk_columns:
                return False
                
            pk_name = pk_columns[0].name
            pk_value = values.get(pk_name)
            
            if pk_value is None:
                return False

            check_query = async_sql.select(1).select_from(table_obj).where(table_obj.c[pk_name] == pk_value).limit(1)
            async with self.engine.connect() as conn:
                result = await conn.execute(check_query)
                if result.scalar() is None:
                    return False

            processed_values = values.copy()
            enc_fields = self.encrypted_fields.get(table_name, [])
            for field in enc_fields:
                if field in processed_values and isinstance(processed_values[field], str) and field != pk_name:
                    processed_values[field] = self._encrypt(processed_values[field])

            update_data = {k: v for k, v in processed_values.items() if k != pk_name}
            if not update_data:
                return True

            update_query = async_sql.update(table_obj).where(table_obj.c[pk_name] == pk_value).values(**update_data)
            
            async with self.engine.begin() as conn:
                await conn.execute(update_query)
                
            return True
            
        except Exception:
            return False

    async def remove(self, table_name: str, values: dict) -> bool:
        if self.engine is None:
            raise RuntimeError("База данных не открыта. Сначала вызовите метод open().")
        
        if not bool(self.tables):
            raise RuntimeError("База данных пуста. Сначала добавьте хотя бы одну таблицу через метод create_table() и метод create_all().")
        
        table_obj = self.tables.get(table_name)
        if table_obj is None:
            raise RuntimeError(f"Выбранная таблица '{table_name}' не найдена. Проверьте правильность имени.")
            
        try:
            pk_columns = list(table_obj.primary_key.columns)
            if not pk_columns:
                return False
                
            pk_name = pk_columns[0].name
            pk_value = values.get(pk_name)
            
            if pk_value is None:
                return False

            check_query = async_sql.select(1).select_from(table_obj).where(table_obj.c[pk_name] == pk_value).limit(1)
            async with self.engine.connect() as conn:
                result = await conn.execute(check_query)
                if result.scalar() is None:
                    return False

            delete_query = async_sql.delete(table_obj).where(table_obj.c[pk_name] == pk_value)
            
            async with self.engine.begin() as conn:
                await conn.execute(delete_query)
                
            for k, v in values.items():
                if "hash" in k.lower() and isinstance(v, str) and v in self.hash_cache:
                    del self.hash_cache[v]
                    
            return True
            
        except Exception:
            return False
