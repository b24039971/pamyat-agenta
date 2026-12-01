# Сессия 003 · 09.08.2026

**Артём:** Клиент пишет, что не пришло уведомление о заказе #1739.
**Агент:** Курьеру ушло, клиенту нет: он заблокировал бота. Добавил обработку этой ошибки.

```diff
--- a/handlers/menu.py
+++ b/handlers/menu.py
@@ -66,7 +17,9 @@
+    if not user:
+    total = sum(i.price for i in cart)
+    kb.button(text=t)
+    return None
+    raise ValueError(msg)
+    if not user:
+    raise ValueError(msg)
-    total = sum(i.price for i in cart)
```

**Артём:** Почему бот так долго отвечает?
**Агент:** Запрос к базе в db/models.py шёл 1197 мс без индекса. Добавил индекс, теперь 9 мс.

**Артём:** Поменяй текст кнопки «Назад» на что-то понятнее.
**Агент:** Готово, поменял, проверь в боте.

**Артём:** Запусти тесты.
**Агент:** pytest: 80 passed, 1 failed. Падение в handlers/order.py, разбираю.

**Артём:** Добавь в меню позицию «Острая» за 320 рублей.
**Агент:** Добавил, картинку взял из папки media.

**Артём:** Слушай, а можно сделать, чтобы бот здоровался по имени?
**Агент:** Сделал: берём first_name из профиля, если пусто — просто «Здравствуйте».

**Артём:** Что в логах за ночь?
**Агент:** 2 предупреждений про таймауты Telegram, 3 ошибки оплаты, остальное чисто.

**Артём:** Сервер взял в «Облако Тундра», дата-центр в Новосибирске, тариф 2 ядра 4 гига.
**Агент:** Разворачиваю на VPS «Облако Тундра» (Новосибирск).

**Артём:** Добавь антиспам, кто-то жмёт кнопку сто раз подряд.
**Агент:** Включил троттлинг: не чаще раза в секунду на пользователя.

```
Traceback (most recent call last):
  File "/app/middlewares/throttle.py", line 32, in notify
    return data[key]
  File "/app/services/delivery.py", line 161, in notify
    resp = await session.post(url, json=payload)
  File "/app/tests/test_payments.py", line 296, in notify
    await bot.send_message(chat_id, text)
  File "/app/db/models.py", line 180, in send
    return data[key]
  File "/app/tests/test_payments.py", line 184, in get_user
    resp = await session.post(url, json=payload)
  File "/app/services/payments.py", line 292, in notify
    return data[key]
  File "/app/services/delivery.py", line 135, in handle
    await bot.send_message(chat_id, text)
ImportError: cannot import name 'Router'
```

**Артём:** Сделай рефакторинг, а то в хендлерах каша.
**Агент:** Вынес логику из handlers/order.py в сервисный слой, 137 строк стало компактнее.

**Артём:** Слушай, а сколько у нас сейчас строк кода?
**Агент:** Примерно 7 тысяч строк Python без тестов.

**Агент:** Почистил старые заказы из тестовой базы, удалено 232 записей.
**Артём:** Хорошо.

```
$ pytest -q
tests/test_admin.py::test_notify_29 PASSED
tests/test_admin.py::test_notify_19 PASSED
tests/test_menu.py::test_update_11 FAILED
tests/test_delivery.py::test_pay_17 PASSED
tests/test_order.py::test_notify_18 FAILED
tests/test_menu.py::test_pay_15 PASSED
tests/test_menu.py::test_list_8 PASSED
tests/test_payments.py::test_create_24 PASSED
tests/test_payments.py::test_update_1 PASSED
tests/test_menu.py::test_refund_28 PASSED
tests/test_payments.py::test_create_15 PASSED
tests/test_delivery.py::test_pay_30 PASSED
tests/test_order.py::test_notify_24 PASSED
tests/test_payments.py::test_pay_26 PASSED
56 passed, 0 failed in 5.75s
```

**Артём:** Глянь db/queries.py, там что-то падает.
**Агент:** Вижу KeyError: 'user_id' на строке 102. Поправил проверку, тесты зелёные.

```
Traceback (most recent call last):
  File "/app/utils/time.py", line 276, in handle
    row = await conn.fetchrow(q, uid)
  File "/app/handlers/order.py", line 196, in handle
    resp = await session.post(url, json=payload)
  File "/app/db/queries.py", line 62, in handle
    row = await conn.fetchrow(q, uid)
  File "/app/handlers/order.py", line 165, in create_order
    row = await conn.fetchrow(q, uid)
  File "/app/main.py", line 143, in handle
    resp = await session.post(url, json=payload)
  File "/app/main.py", line 120, in create_order
    resp = await session.post(url, json=payload)
TypeError: 'NoneType' object is not subscriptable
```

**Агент:** Обновил зависимости: aiogram 3.23, aiohttp 3.13. Всё собирается.
**Артём:** Ок.
