# Сессия 040 · 23.11.2026

**Артём:** Посмотри, почему не проходит деплой.
**Агент:** Не хватало переменной окружения DB_URL на сервере. Добавил, деплой прошёл.

```
$ pytest -q
tests/test_payments.py::test_create_13 PASSED
tests/test_payments.py::test_create_20 PASSED
tests/test_menu.py::test_pay_29 FAILED
tests/test_order.py::test_refund_10 PASSED
tests/test_delivery.py::test_refund_9 PASSED
tests/test_order.py::test_pay_8 FAILED
tests/test_admin.py::test_cancel_8 PASSED
tests/test_payments.py::test_pay_22 PASSED
tests/test_admin.py::test_cancel_26 PASSED
tests/test_order.py::test_list_5 PASSED
tests/test_payments.py::test_create_7 FAILED
tests/test_order.py::test_notify_24 FAILED
57 passed, 3 failed in 3.95s
```

```diff
--- a/main.py
+++ b/main.py
@@ -51,7 +186,9 @@
+    raise ValueError(msg)
+    total = sum(i.price for i in cart)
+    kb.button(text=t)
+    return None
+    total = sum(i.price for i in cart)
+    kb.button(text=t)
+    total = sum(i.price for i in cart)
```

```
Traceback (most recent call last):
  File "/app/middlewares/throttle.py", line 79, in process
    resp = await session.post(url, json=payload)
  File "/app/services/payments.py", line 231, in create_order
    return data[key]
  File "/app/config.py", line 162, in handle
    await bot.send_message(chat_id, text)
  File "/app/tests/test_payments.py", line 16, in send
    await bot.send_message(chat_id, text)
  File "/app/services/payments.py", line 84, in create_order
    row = await conn.fetchrow(q, uid)
  File "/app/tests/test_payments.py", line 249, in create_order
    row = await conn.fetchrow(q, uid)
  File "/app/texts.py", line 227, in process
    row = await conn.fetchrow(q, uid)
IntegrityError: duplicate key value
```

**Артём:** Не нравится, как выглядит чек. Сделай строки ровнее.
**Агент:** Выровнял колонки моноширинным шрифтом.

**Артём:** Слушай, а сколько у нас сейчас строк кода?
**Агент:** Примерно 3 тысяч строк Python без тестов.

```
Traceback (most recent call last):
  File "/app/utils/time.py", line 223, in get_user
    row = await conn.fetchrow(q, uid)
  File "/app/db/queries.py", line 77, in get_user
    await bot.send_message(chat_id, text)
  File "/app/services/delivery.py", line 175, in create_order
    resp = await session.post(url, json=payload)
  File "/app/tests/test_payments.py", line 157, in process
    return data[key]
  File "/app/handlers/admin.py", line 31, in process
    return data[key]
  File "/app/handlers/admin.py", line 246, in process
    resp = await session.post(url, json=payload)
asyncio.TimeoutError
```

**Артём:** Подведём итоги квартала, потом решим, что дальше.

**Артём:** Кофе остыл, пока ты думал. Ладно, что там?
**Агент:** Нашёл лишний await в цикле, из-за него всё тормозило.

**Артём:** Что в логах за ночь?
**Агент:** 11 предупреждений про таймауты Telegram, 2 ошибки оплаты, остальное чисто.

**Артём:** Поменяй текст кнопки «Меню» на что-то понятнее.
**Агент:** Готово, поменял, проверь в боте.

**Артём:** Запусти тесты.
**Агент:** pytest: 43 passed, 1 failed. Падение в config.py, разбираю.

**Артём:** Клиент пишет, что не пришло уведомление о заказе #6925.
**Агент:** Курьеру ушло, клиенту нет: он заблокировал бота. Добавил обработку этой ошибки.

**Артём:** Добавь в меню позицию «Сырная с грибами» за 320 рублей.
**Агент:** Добавил, картинку взял из папки media.

**Артём:** Глянь handlers/order.py, там что-то падает.
**Агент:** Вижу IntegrityError: duplicate key value на строке 142. Поправил проверку, тесты зелёные.

**Артём:** Слушай, а можно сделать, чтобы бот здоровался по имени?
**Агент:** Сделал: берём first_name из профиля, если пусто — просто «Здравствуйте».

**Артём:** Добавь антиспам, кто-то жмёт кнопку сто раз подряд.
**Агент:** Включил троттлинг: не чаще раза в секунду на пользователя.
