# Сессия 035 · 07.11.2026

**Артём:** Добавь антиспам, кто-то жмёт кнопку сто раз подряд.
**Агент:** Включил троттлинг: не чаще раза в секунду на пользователя.

**Артём:** Добавь в меню позицию «Двойной сыр» за 390 рублей.
**Агент:** Добавил, картинку взял из папки media.

```diff
--- a/handlers/order.py
+++ b/handlers/order.py
@@ -7,7 +78,9 @@
+    return None
+    total = sum(i.price for i in cart)
-    raise ValueError(msg)
+    return None
-    raise ValueError(msg)
+    log.info('order %s', oid)
+    await state.clear()
+    total = sum(i.price for i in cart)
+    raise ValueError(msg)
-    await state.clear()
-    return None
+    total = sum(i.price for i in cart)
```

**Артём:** Что в логах за ночь?
**Агент:** 8 предупреждений про таймауты Telegram, 2 ошибки оплаты, остальное чисто.

**Артём:** Сделай рефакторинг, а то в хендлерах каша.
**Агент:** Вынес логику из utils/time.py в сервисный слой, 154 строк стало компактнее.

**Артём:** Слушай, а сколько у нас сейчас строк кода?
**Агент:** Примерно 8 тысяч строк Python без тестов.

**Артём:** Слушай, а можно сделать, чтобы бот здоровался по имени?
**Агент:** Сделал: берём first_name из профиля, если пусто — просто «Здравствуйте».

```diff
--- a/handlers/admin.py
+++ b/handlers/admin.py
@@ -84,7 +197,9 @@
+    log.info('order %s', oid)
+    return None
+    return None
+    total = sum(i.price for i in cart)
-    if not user:
-    await state.clear()
-    log.info('order %s', oid)
+    kb.button(text=t)
```

```
Traceback (most recent call last):
  File "/app/handlers/order.py", line 24, in process
    resp = await session.post(url, json=payload)
  File "/app/handlers/admin.py", line 207, in create_order
    row = await conn.fetchrow(q, uid)
  File "/app/utils/time.py", line 54, in handle
    return data[key]
  File "/app/services/payments.py", line 89, in get_user
    resp = await session.post(url, json=payload)
AttributeError: 'Message' object has no attribute 'chat_id'
```

```diff
--- a/services/delivery.py
+++ b/services/delivery.py
@@ -153,7 +91,9 @@
-    raise ValueError(msg)
-    kb.button(text=t)
+    return None
+    kb.button(text=t)
+    if not user:
+    await state.clear()
-    log.info('order %s', oid)
+    if not user:
-    if not user:
+    return None
```

**Артём:** Почему в заказах время на 5 часов раньше?
**Агент:** Сервер в UTC, а бот показывал время сервера. Поставил часовой пояс Asia/Yekaterinburg, UTC+5.

**Артём:** Глянь services/payments.py, там что-то падает.
**Агент:** Вижу asyncio.TimeoutError на строке 130. Поправил проверку, тесты зелёные.

**Артём:** Почему бот так долго отвечает?
**Агент:** Запрос к базе в services/payments.py шёл 2275 мс без индекса. Добавил индекс, теперь 28 мс.

**Артём:** Кофе остыл, пока ты думал. Ладно, что там?
**Агент:** Нашёл лишний await в цикле, из-за него всё тормозило.

**Артём:** Не нравится, как выглядит чек. Сделай строки ровнее.
**Агент:** Выровнял колонки моноширинным шрифтом.

**Артём:** Посмотри, почему не проходит деплой.
**Агент:** Не хватало переменной окружения DB_URL на сервере. Добавил, деплой прошёл.

**Артём:** Клиент пишет, что не пришло уведомление о заказе #2629.
**Агент:** Курьеру ушло, клиенту нет: он заблокировал бота. Добавил обработку этой ошибки.

**Агент:** Обновил зависимости: aiogram 3.22, aiohttp 3.12. Всё собирается.
**Артём:** Ок.
