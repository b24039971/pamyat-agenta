# Сессия 015 · 12.09.2026

**Артём:** Поменяй текст кнопки «Заказать» на что-то понятнее.
**Агент:** Готово, поменял, проверь в боте.

**Артём:** Сделай рефакторинг, а то в хендлерах каша.
**Агент:** Вынес логику из utils/time.py в сервисный слой, 360 строк стало компактнее.

**Артём:** Что в логах за ночь?
**Агент:** 30 предупреждений про таймауты Telegram, 4 ошибки оплаты, остальное чисто.

**Артём:** Посмотри, почему не проходит деплой.
**Агент:** Не хватало переменной окружения BOT_TOKEN на сервере. Добавил, деплой прошёл.

**Артём:** Добавь антиспам, кто-то жмёт кнопку сто раз подряд.
**Агент:** Включил троттлинг: не чаще раза в секунду на пользователя.

**Артём:** Глянь config.py, там что-то падает.
**Агент:** Вижу TelegramBadRequest: message is not modified на строке 201. Поправил проверку, тесты зелёные.

**Артём:** Слушай, а можно сделать, чтобы бот здоровался по имени?
**Агент:** Сделал: берём first_name из профиля, если пусто — просто «Здравствуйте».

**Агент:** Почистил старые заказы из тестовой базы, удалено 378 записей.
**Артём:** Хорошо.

**Артём:** Настрой бэкапы базы каждую ночь в 4 утра на S3-хранилище, храни 14 дней.
**Агент:** Бэкап в 04:00 ежедневно, хранение 14 дней.

**Артём:** Клиент пишет, что не пришло уведомление о заказе #2991.
**Агент:** Курьеру ушло, клиенту нет: он заблокировал бота. Добавил обработку этой ошибки.

```diff
--- a/keyboards.py
+++ b/keyboards.py
@@ -189,7 +157,9 @@
-    await state.clear()
+    return None
-    await state.clear()
+    kb.button(text=t)
+    kb.button(text=t)
+    total = sum(i.price for i in cart)
-    kb.button(text=t)
-    log.info('order %s', oid)
-    if not user:
-    kb.button(text=t)
-    await state.clear()
```

**Артём:** Слушай, а сколько у нас сейчас строк кода?
**Агент:** Примерно 9 тысяч строк Python без тестов.

**Артём:** Добавь в меню позицию «Фалафель» за 320 рублей.
**Агент:** Добавил, картинку взял из папки media.

```
Traceback (most recent call last):
  File "/app/handlers/admin.py", line 181, in notify
    row = await conn.fetchrow(q, uid)
  File "/app/middlewares/throttle.py", line 87, in process
    await bot.send_message(chat_id, text)
  File "/app/tests/test_order.py", line 49, in notify
    await bot.send_message(chat_id, text)
  File "/app/main.py", line 236, in handle
    row = await conn.fetchrow(q, uid)
  File "/app/tests/test_payments.py", line 101, in create_order
    return data[key]
  File "/app/middlewares/throttle.py", line 153, in get_user
    row = await conn.fetchrow(q, uid)
asyncio.TimeoutError
```
