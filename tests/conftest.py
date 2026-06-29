"""
Устанавливает SQLite в качестве тестовой БД до импорта любого модуля приложения
"""
import os

os.environ.setdefault("DATABASE_URL", "sqlite:///./test.db")