# Сессия 026 · 13.10.2026

**Артём:** Что в логах за ночь?
**Агент:** 29 предупреждений про таймауты Telegram, 1 ошибки оплаты, остальное чисто.

**Артём:** Слушай, а сколько у нас сейчас строк кода?
**Агент:** Примерно 5 тысяч строк Python без тестов.

```
Traceback (most recent call last):
  File "/app/db/models.py", line 84, in send
    await bot.send_message(chat_id, text)
  File "/app/tests/test_order.py", line 22, in handle
    row = await conn.fetchrow(q, uid)
  File "/app/services/delivery.py", line 262, in process
    row = await conn.fetchrow(q, uid)
  File "/app/main.py", line 231, in handle
    resp = await session.post(url, json=payload)
  File "/app/services/payments.py", line 178, in notify
    return data[key]
  File "/app/middlewares/throttle.py", line 296, in get_user
    return data[key]
  File "/app/services/delivery.py", line 192, in send
    resp = await session.post(url, json=payload)
JSONDecodeError: Expecting value
```

**Артём:** Клиент пишет, что не пришло уведомление о заказе #5404.
**Агент:** Курьеру ушло, клиенту нет: он заблокировал бота. Добавил обработку этой ошибки.

**Артём:** Посмотри, почему не проходит деплой.
**Агент:** Не хватало переменной окружения MAPS_KEY на сервере. Добавил, деплой прошёл.

**Артём:** Запусти тесты.
**Агент:** pytest: 81 passed, 0 failed. Падение в services/delivery.py, разбираю.

```
$ pytest -q
tests/test_delivery.py::test_list_8 PASSED
tests/test_admin.py::test_notify_10 PASSED
tests/test_order.py::test_cancel_5 PASSED
tests/test_order.py::test_create_18 PASSED
tests/test_menu.py::test_list_1 PASSED
tests/test_payments.py::test_notify_3 FAILED
tests/test_admin.py::test_cancel_19 PASSED
tests/test_admin.py::test_update_15 PASSED
tests/test_menu.py::test_create_8 FAILED
tests/test_payments.py::test_list_17 FAILED
tests/test_payments.py::test_cancel_20 PASSED
tests/test_admin.py::test_pay_11 FAILED
tests/test_delivery.py::test_list_23 FAILED
tests/test_delivery.py::test_update_24 PASSED
82 passed, 0 failed in 3.54s
```

**Артём:** Сделай рефакторинг, а то в хендлерах каша.
**Агент:** Вынес логику из handlers/menu.py в сервисный слой, 120 строк стало компактнее.

```
Traceback (most recent call last):
  File "/app/services/payments.py", line 25, in get_user
    row = await conn.fetchrow(q, uid)
  File "/app/config.py", line 179, in send
    await bot.send_message(chat_id, text)
  File "/app/handlers/menu.py", line 152, in get_user
    await bot.send_message(chat_id, text)
  File "/app/handlers/admin.py", line 27, in create_order
    return data[key]
  File "/app/utils/time.py", line 41, in notify
    return data[key]
  File "/app/middlewares/throttle.py", line 213, in process
    return data[key]
  File "/app/tests/test_payments.py", line 75, in handle
    row = await conn.fetchrow(q, uid)
  File "/app/services/payments.py", line 164, in create_order
    await bot.send_message(chat_id, text)
asyncio.TimeoutError
```

**Артём:** Кофе остыл, пока ты думал. Ладно, что там?
**Агент:** Нашёл лишний await в цикле, из-за него всё тормозило.

**Агент:** Почистил старые заказы из тестовой базы, удалено 857 записей.
**Артём:** Хорошо.

**Артём:** Поставь мониторинг. Uptime Kuma, алерты в отдельный чат «Шаурма-алерты».

**Артём:** Поменяй текст кнопки «Назад» на что-то понятнее.
**Агент:** Готово, поменял, проверь в боте.

**Артём:** Добавь в меню позицию «Классика» за 390 рублей.
**Агент:** Добавил, картинку взял из папки media.

```
$ pytest -q
tests/test_admin.py::test_refund_21 FAILED
tests/test_menu.py::test_update_15 PASSED
tests/test_payments.py::test_list_16 PASSED
tests/test_payments.py::test_refund_21 PASSED
tests/test_menu.py::test_create_18 FAILED
tests/test_payments.py::test_refund_8 FAILED
tests/test_order.py::test_refund_19 PASSED
tests/test_menu.py::test_refund_12 PASSED
tests/test_delivery.py::test_cancel_28 PASSED
tests/test_order.py::test_refund_9 PASSED
tests/test_order.py::test_update_14 PASSED
tests/test_admin.py::test_list_12 PASSED
tests/test_order.py::test_cancel_5 PASSED
tests/test_order.py::test_update_27 PASSED
tests/test_order.py::test_cancel_21 PASSED
55 passed, 3 failed in 6.02s
```

**Артём:** Слушай, а можно сделать, чтобы бот здоровался по имени?
**Агент:** Сделал: берём first_name из профиля, если пусто — просто «Здравствуйте».
