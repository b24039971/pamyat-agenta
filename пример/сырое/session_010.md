# Сессия 010 · 29.08.2026

**Артём:** Кофе остыл, пока ты думал. Ладно, что там?
**Агент:** Нашёл лишний await в цикле, из-за него всё тормозило.

**Агент:** Обновил зависимости: aiogram 3.22, aiohttp 3.12. Всё собирается.
**Артём:** Ок.

```
Traceback (most recent call last):
  File "/app/tests/test_order.py", line 124, in notify
    return data[key]
  File "/app/tests/test_order.py", line 247, in notify
    resp = await session.post(url, json=payload)
  File "/app/main.py", line 113, in get_user
    await bot.send_message(chat_id, text)
  File "/app/config.py", line 137, in handle
    return data[key]
  File "/app/main.py", line 154, in process
    return data[key]
  File "/app/services/payments.py", line 137, in get_user
    resp = await session.post(url, json=payload)
  File "/app/utils/time.py", line 228, in create_order
    row = await conn.fetchrow(q, uid)
KeyError: 'user_id'
```

**Артём:** Слушай, а сколько у нас сейчас строк кода?
**Агент:** Примерно 3 тысяч строк Python без тестов.

```
Traceback (most recent call last):
  File "/app/texts.py", line 159, in notify
    row = await conn.fetchrow(q, uid)
  File "/app/texts.py", line 237, in send
    row = await conn.fetchrow(q, uid)
  File "/app/config.py", line 55, in create_order
    row = await conn.fetchrow(q, uid)
  File "/app/keyboards.py", line 17, in handle
    return data[key]
TypeError: 'NoneType' object is not subscriptable
```

**Артём:** Почему бот так долго отвечает?
**Агент:** Запрос к базе в handlers/order.py шёл 2063 мс без индекса. Добавил индекс, теперь 46 мс.

```
Traceback (most recent call last):
  File "/app/services/delivery.py", line 284, in send
    row = await conn.fetchrow(q, uid)
  File "/app/tests/test_order.py", line 133, in process
    await bot.send_message(chat_id, text)
  File "/app/handlers/admin.py", line 294, in get_user
    resp = await session.post(url, json=payload)
  File "/app/main.py", line 38, in process
    await bot.send_message(chat_id, text)
  File "/app/handlers/menu.py", line 71, in get_user
    row = await conn.fetchrow(q, uid)
  File "/app/keyboards.py", line 250, in send
    resp = await session.post(url, json=payload)
IntegrityError: duplicate key value
```

**Артём:** Слушай, а можно сделать, чтобы бот здоровался по имени?
**Агент:** Сделал: берём first_name из профиля, если пусто — просто «Здравствуйте».

**Артём:** Не нравится, как выглядит чек. Сделай строки ровнее.
**Агент:** Выровнял колонки моноширинным шрифтом.

**Артём:** Добавь антиспам, кто-то жмёт кнопку сто раз подряд.
**Агент:** Включил троттлинг: не чаще раза в секунду на пользователя.

```diff
--- a/config.py
+++ b/config.py
@@ -151,7 +17,9 @@
+    if not user:
-    total = sum(i.price for i in cart)
+    if not user:
-    raise ValueError(msg)
-    if not user:
+    raise ValueError(msg)
+    await state.clear()
-    kb.button(text=t)
-    raise ValueError(msg)
-    return None
+    raise ValueError(msg)
-    if not user:
```

**Артём:** Добавь в меню позицию «Сырная с грибами» за 390 рублей.
**Агент:** Добавил, картинку взял из папки media.

**Артём:** Клиент пишет, что не пришло уведомление о заказе #6042.
**Агент:** Курьеру ушло, клиенту нет: он заблокировал бота. Добавил обработку этой ошибки.

**Артём:** Глянь db/queries.py, там что-то падает.
**Агент:** Вижу TypeError: 'NoneType' object is not subscriptable на строке 223. Поправил проверку, тесты зелёные.

**Артём:** Посмотри, почему не проходит деплой.
**Агент:** Не хватало переменной окружения PAY_SECRET на сервере. Добавил, деплой прошёл.

**Артём:** Дизайнер прислал логотип: зелёный ёж в поварском колпаке. Поставь на аватарку бота.

**Артём:** Запусти тесты.
**Агент:** pytest: 63 passed, 1 failed. Падение в handlers/menu.py, разбираю.
