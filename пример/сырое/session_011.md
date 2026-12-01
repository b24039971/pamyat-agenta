# Сессия 011 · 31.08.2026

**Артём:** Не нравится, как выглядит чек. Сделай строки ровнее.
**Агент:** Выровнял колонки моноширинным шрифтом.

**Артём:** Слушай, а можно сделать, чтобы бот здоровался по имени?
**Агент:** Сделал: берём first_name из профиля, если пусто — просто «Здравствуйте».

```
Traceback (most recent call last):
  File "/app/tests/test_payments.py", line 151, in get_user
    resp = await session.post(url, json=payload)
  File "/app/db/models.py", line 69, in notify
    return data[key]
  File "/app/middlewares/throttle.py", line 207, in create_order
    resp = await session.post(url, json=payload)
  File "/app/middlewares/throttle.py", line 140, in get_user
    return data[key]
  File "/app/db/models.py", line 193, in handle
    await bot.send_message(chat_id, text)
  File "/app/middlewares/throttle.py", line 74, in handle
    resp = await session.post(url, json=payload)
  File "/app/db/queries.py", line 221, in create_order
    resp = await session.post(url, json=payload)
  File "/app/db/queries.py", line 18, in handle
    row = await conn.fetchrow(q, uid)
AttributeError: 'Message' object has no attribute 'chat_id'
```

**Артём:** Добавь в меню позицию «Вегетарианская» за 290 рублей.
**Агент:** Добавил, картинку взял из папки media.

```diff
--- a/tests/test_payments.py
+++ b/tests/test_payments.py
@@ -32,7 +179,9 @@
-    if not user:
+    if not user:
+    return None
-    log.info('order %s', oid)
-    log.info('order %s', oid)
-    total = sum(i.price for i in cart)
+    await state.clear()
+    kb.button(text=t)
-    kb.button(text=t)
+    return None
-    return None
+    log.info('order %s', oid)
```

**Артём:** Посмотри, почему не проходит деплой.
**Агент:** Не хватало переменной окружения DB_URL на сервере. Добавил, деплой прошёл.

**Артём:** Клиент пишет, что не пришло уведомление о заказе #7013.
**Агент:** Курьеру ушло, клиенту нет: он заблокировал бота. Добавил обработку этой ошибки.

**Артём:** Тундра лежала шесть часов ночью, заказы терялись. Всё, переезжаем. Взял сервер в «Кедр Хост», это Казань.
**Агент:** Переезд на «Кедр Хост» (Казань) завершён, DNS обновлён. Причина — простой «Облака Тундра» 6 часов.

```
Traceback (most recent call last):
  File "/app/db/models.py", line 225, in send
    resp = await session.post(url, json=payload)
  File "/app/middlewares/throttle.py", line 253, in create_order
    resp = await session.post(url, json=payload)
  File "/app/middlewares/throttle.py", line 145, in notify
    await bot.send_message(chat_id, text)
  File "/app/tests/test_payments.py", line 72, in process
    await bot.send_message(chat_id, text)
  File "/app/config.py", line 28, in get_user
    await bot.send_message(chat_id, text)
  File "/app/utils/time.py", line 276, in handle
    row = await conn.fetchrow(q, uid)
  File "/app/keyboards.py", line 29, in send
    await bot.send_message(chat_id, text)
  File "/app/services/delivery.py", line 52, in process
    resp = await session.post(url, json=payload)
TelegramBadRequest: message is not modified
```

**Артём:** Слушай, а сколько у нас сейчас строк кода?
**Агент:** Примерно 6 тысяч строк Python без тестов.

**Артём:** Кофе остыл, пока ты думал. Ладно, что там?
**Агент:** Нашёл лишний await в цикле, из-за него всё тормозило.

**Артём:** Сделай рефакторинг, а то в хендлерах каша.
**Агент:** Вынес логику из db/queries.py в сервисный слой, 146 строк стало компактнее.

**Артём:** Поменяй текст кнопки «Заказать» на что-то понятнее.
**Агент:** Готово, поменял, проверь в боте.

**Артём:** Что в логах за ночь?
**Агент:** 12 предупреждений про таймауты Telegram, 1 ошибки оплаты, остальное чисто.

**Агент:** Обновил зависимости: aiogram 3.23, aiohttp 3.13. Всё собирается.
**Артём:** Ок.

**Артём:** Глянь services/delivery.py, там что-то падает.
**Агент:** Вижу asyncio.TimeoutError на строке 30. Поправил проверку, тесты зелёные.
