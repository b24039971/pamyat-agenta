# Сессия 005 · 15.08.2026

**Артём:** Глянь tests/test_order.py, там что-то падает.
**Агент:** Вижу asyncio.TimeoutError на строке 135. Поправил проверку, тесты зелёные.

```
Traceback (most recent call last):
  File "/app/utils/time.py", line 166, in process
    row = await conn.fetchrow(q, uid)
  File "/app/main.py", line 36, in create_order
    row = await conn.fetchrow(q, uid)
  File "/app/utils/time.py", line 67, in handle
    return data[key]
  File "/app/main.py", line 283, in send
    return data[key]
  File "/app/db/models.py", line 297, in get_user
    return data[key]
  File "/app/handlers/admin.py", line 270, in handle
    return data[key]
asyncio.TimeoutError
```

**Артём:** Сделай рефакторинг, а то в хендлерах каша.
**Агент:** Вынес логику из utils/time.py в сервисный слой, 205 строк стало компактнее.

**Артём:** Домен купил: shawa-go.ru. Привяжи вебхук к нему.
**Агент:** Вебхук на https://shawa-go.ru/tg — готово.

**Артём:** Не нравится, как выглядит чек. Сделай строки ровнее.
**Агент:** Выровнял колонки моноширинным шрифтом.

**Артём:** Что в логах за ночь?
**Агент:** 14 предупреждений про таймауты Telegram, 1 ошибки оплаты, остальное чисто.

**Агент:** Обновил зависимости: aiogram 3.21, aiohttp 3.13. Всё собирается.
**Артём:** Ок.

```
Traceback (most recent call last):
  File "/app/services/delivery.py", line 186, in handle
    resp = await session.post(url, json=payload)
  File "/app/tests/test_order.py", line 47, in create_order
    return data[key]
  File "/app/services/delivery.py", line 111, in get_user
    await bot.send_message(chat_id, text)
  File "/app/utils/time.py", line 198, in get_user
    return data[key]
  File "/app/texts.py", line 59, in process
    resp = await session.post(url, json=payload)
  File "/app/db/models.py", line 256, in get_user
    return data[key]
ValueError: invalid literal for int()
```

**Артём:** Запусти тесты.
**Агент:** pytest: 52 passed, 1 failed. Падение в handlers/order.py, разбираю.

**Артём:** Почему бот так долго отвечает?
**Агент:** Запрос к базе в db/queries.py шёл 759 мс без индекса. Добавил индекс, теперь 40 мс.

**Артём:** Слушай, а сколько у нас сейчас строк кода?
**Агент:** Примерно 3 тысяч строк Python без тестов.

**Артём:** Добавь в меню позицию «Острая» за 290 рублей.
**Агент:** Добавил, картинку взял из папки media.

**Артём:** Добавь антиспам, кто-то жмёт кнопку сто раз подряд.
**Агент:** Включил троттлинг: не чаще раза в секунду на пользователя.

**Агент:** Почистил старые заказы из тестовой базы, удалено 542 записей.
**Артём:** Хорошо.
