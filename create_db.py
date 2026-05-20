# create_db.py
# Скрипт для создания таблиц в базе данных
# Запускается ОДИН РАЗ при первом развёртывании

from app import app, db

with app.app_context():
    # Создаём все таблицы
    db.create_all()
    
    print("=" * 50)
    print("✅ База данных успешно создана!")
    print(f"📁 Таблицы: {list(db.metadata.tables.keys())}")
    print("=" * 50)