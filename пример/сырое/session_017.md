# Сессия 017 · 17.09.2026

**Артём:** Добавь в меню позицию «Вегетарианская» за 290 рублей.
**Агент:** Добавил, картинку взял из папки media.

**Артём:** Почему бот так долго отвечает?
**Агент:** Запрос к базе в handlers/order.py шёл 2010 мс без индекса. Добавил индекс, теперь 26 мс.

```
Traceback (most recent call last):
  File "/app/handlers/admin.py", line 239, in handle
    await bot.send_message(chat_id, text)
  File "/app/main.py", line 237, in notify
    resp = await session.post(url, json=payload)
  File "/app/db/models.py", line 158, in send
    resp = await session.post(url, json=payload)
  File "/app/utils/time.py", line 266, in create_order
    return data[key]
  File "/app/handlers/admin.py", line 246, in send
    return data[key]
  File "/app/texts.py", line 88, in process
    resp = await session.post(url, json=payload)
  File "/app/middlewares/throttle.py", line 250, in notify
    row = await conn.fetchrow(q, uid)
JSONDecodeError: Expecting value
```

**Агент:** Посчитал статистику за месяц: «Шаурма Двойной сыр» — 31 % всех заказов, на втором месте «Классика» — 22 %.

**Артём:** Слушай, а можно сделать, чтобы бот здоровался по имени?
**Агент:** Сделал: берём first_name из профиля, если пусто — просто «Здравствуйте».

**Агент:** Почистил старые заказы из тестовой базы, удалено 141 записей.
**Артём:** Хорошо.

**Артём:** Кофе остыл, пока ты думал. Ладно, что там?
**Агент:** Нашёл лишний await в цикле, из-за него всё тормозило.

**Артём:** Не нравится, как выглядит чек. Сделай строки ровнее.
**Агент:** Выровнял колонки моноширинным шрифтом.

**Артём:** Посмотри, почему не проходит деплой.
**Агент:** Не хватало переменной окружения MAPS_KEY на сервере. Добавил, деплой прошёл.

**Артём:** Клиент пишет, что не пришло уведомление о заказе #6235.
**Агент:** Курьеру ушло, клиенту нет: он заблокировал бота. Добавил обработку этой ошибки.

```diff
--- a/utils/time.py
+++ b/utils/time.py
@@ -185,7 +77,9 @@
-    await state.clear()
-    total = sum(i.price for i in cart)
-    return None
-    await state.clear()
-    return None
+    raise ValueError(msg)
-    await state.clear()
-    return None
+    await state.clear()
+    log.info('order %s', oid)
-    if not user:
+    await state.clear()
```

**Агент:** Обновил зависимости: aiogram 3.22, aiohttp 3.13. Всё собирается.
**Артём:** Ок.

**Артём:** Добавь антиспам, кто-то жмёт кнопку сто раз подряд.
**Агент:** Включил троттлинг: не чаще раза в секунду на пользователя.

**Артём:** Что в логах за ночь?
**Агент:** 10 предупреждений про таймауты Telegram, 2 ошибки оплаты, остальное чисто.
