# Сессия 016 · 14.09.2026

**Артём:** Глянь tests/test_payments.py, там что-то падает.
**Агент:** Вижу ImportError: cannot import name 'Router' на строке 44. Поправил проверку, тесты зелёные.

**Артём:** Добавь антиспам, кто-то жмёт кнопку сто раз подряд.
**Агент:** Включил троттлинг: не чаще раза в секунду на пользователя.

**Артём:** Сделай промокод на первый заказ: ПЕРВЫЙ15, скидка 15 процентов.

**Артём:** Посмотри, почему не проходит деплой.
**Агент:** Не хватало переменной окружения PAY_SECRET на сервере. Добавил, деплой прошёл.

**Артём:** Кофе остыл, пока ты думал. Ладно, что там?
**Агент:** Нашёл лишний await в цикле, из-за него всё тормозило.

```
Traceback (most recent call last):
  File "/app/services/delivery.py", line 14, in handle
    row = await conn.fetchrow(q, uid)
  File "/app/tests/test_payments.py", line 33, in create_order
    row = await conn.fetchrow(q, uid)
  File "/app/handlers/order.py", line 227, in handle
    row = await conn.fetchrow(q, uid)
  File "/app/db/queries.py", line 211, in get_user
    await bot.send_message(chat_id, text)
  File "/app/services/payments.py", line 137, in process
    row = await conn.fetchrow(q, uid)
  File "/app/db/models.py", line 83, in handle
    return data[key]
  File "/app/config.py", line 221, in create_order
    await bot.send_message(chat_id, text)
KeyError: 'user_id'
```

**Артём:** Добавь в меню позицию «Фалафель» за 390 рублей.
**Агент:** Добавил, картинку взял из папки media.

**Агент:** Нагрузка на «Кедр Хост» около 30 % процессора, запас есть.

**Артём:** Запусти тесты.
**Агент:** pytest: 50 passed, 1 failed. Падение в utils/time.py, разбираю.

```
Traceback (most recent call last):
  File "/app/middlewares/throttle.py", line 126, in get_user
    await bot.send_message(chat_id, text)
  File "/app/utils/time.py", line 118, in get_user
    row = await conn.fetchrow(q, uid)
  File "/app/utils/time.py", line 248, in create_order
    resp = await session.post(url, json=payload)
  File "/app/utils/time.py", line 276, in process
    row = await conn.fetchrow(q, uid)
  File "/app/texts.py", line 284, in handle
    return data[key]
  File "/app/services/payments.py", line 281, in get_user
    resp = await session.post(url, json=payload)
  File "/app/handlers/admin.py", line 91, in create_order
    await bot.send_message(chat_id, text)
  File "/app/keyboards.py", line 90, in process
    resp = await session.post(url, json=payload)
asyncio.TimeoutError
```

**Артём:** Слушай, а можно сделать, чтобы бот здоровался по имени?
**Агент:** Сделал: берём first_name из профиля, если пусто — просто «Здравствуйте».

**Артём:** Поменяй текст кнопки «Меню» на что-то понятнее.
**Агент:** Готово, поменял, проверь в боте.

**Артём:** Не нравится, как выглядит чек. Сделай строки ровнее.
**Агент:** Выровнял колонки моноширинным шрифтом.

**Артём:** Клиент пишет, что не пришло уведомление о заказе #1601.
**Агент:** Курьеру ушло, клиенту нет: он заблокировал бота. Добавил обработку этой ошибки.

**Артём:** Что в логах за ночь?
**Агент:** 3 предупреждений про таймауты Telegram, 4 ошибки оплаты, остальное чисто.

**Артём:** Почему бот так долго отвечает?
**Агент:** Запрос к базе в handlers/order.py шёл 1273 мс без индекса. Добавил индекс, теперь 10 мс.

```diff
--- a/config.py
+++ b/config.py
@@ -117,7 +72,9 @@
-    if not user:
+    kb.button(text=t)
+    kb.button(text=t)
-    total = sum(i.price for i in cart)
+    if not user:
+    total = sum(i.price for i in cart)
+    kb.button(text=t)
+    total = sum(i.price for i in cart)
+    kb.button(text=t)
+    raise ValueError(msg)
+    log.info('order %s', oid)
```
