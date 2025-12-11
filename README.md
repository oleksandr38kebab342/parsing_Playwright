# Parser App + Playwright

Автоматизована обробка товарів з brain.com.ua із збереженням у PostgreSQL.

## Швидкий старт

### 1. Запустити Docker БД та ініціалізувати:
```bash
docker-compose up -d postgres
python initialize_db.py
```

### 2. Запустити парсинг:
```bash
python modules/1_fetch_brain_product.py
```

Скрипт знайде перший товар за запитом, збере характеристики та зберігатиме у БД. Браузер буде видимим.

---

## Структура
- parser_app/ — Django-проєкт і моделі.
- modules/ — скрипти парсингу.
- results/ — готові результати.
- json/ — примітки й примери.
- files/ — завантажені файли.



## Моделі
Дані зберігаються у `parser_app.models.Product` (основні поля та характеристика як словник) і `parser_app.models.ProductImage` (посилання на фото).


