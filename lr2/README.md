# Лабораторная работа № 2 · Платформа аренды настольных игр

Выполнил Яныбин В. Ю., ИВТ-ПО-401Б. Пять сервисов соответствуют контекстам из ЛР1. Подключение к SQLite через SQLModel выполнено по примеру практической работы № 7.

## Запуск на Windows

Из корня репозитория подготовьте окружение:

```powershell
Set-Location lr2
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Выполните следующие команды из каталога `lr2` в пяти отдельных терминалах:

```powershell
.\.venv\Scripts\python.exe -m uvicorn main:users_app --port 8101
.\.venv\Scripts\python.exe -m uvicorn main:catalog_app --port 8102
.\.venv\Scripts\python.exe -m uvicorn main:bookings_app --port 8103
.\.venv\Scripts\python.exe -m uvicorn main:rentals_app --port 8104
.\.venv\Scripts\python.exe -m uvicorn main:payments_app --port 8105
```

| Сервис | Swagger UI | Таблицы |
| --- | --- | --- |
| Пользователи | [8101/docs](http://127.0.0.1:8101/docs) | `users` |
| Каталог | [8102/docs](http://127.0.0.1:8102/docs) | `games`, `game_copies` |
| Бронирование | [8103/docs](http://127.0.0.1:8103/docs) | `bookings` |
| Аренда | [8104/docs](http://127.0.0.1:8104/docs) | `rentals`, `extension_requests` |
| Платежи | [8105/docs](http://127.0.0.1:8105/docs) | `payments`, `refunds` |

При первом запуске каждый сервис создаёт свой файл в `lr2/data/`. Для отдельного набора данных задайте `LAB2_DATA_DIR` перед запуском. Если вы меняете порты, задайте соответствующие адреса в переменных `LAB2_USERS_URL`, `LAB2_CATALOG_URL`, `LAB2_BOOKINGS_URL`, `LAB2_RENTALS_URL`, `LAB2_PAYMENTS_URL`.

В [веб-интерфейсе](http://127.0.0.1:8102/ui/) можно просмотреть записи всех пяти сервисов. Создание и изменение записей выполняются через Swagger UI.

## Проверка сквозного сценария

1. В сервисе пользователей вызовите `POST /users/` с именем, электронной почтой и паролем длиной от восьми символов. Сохраните полученный `id`.
2. В каталоге вызовите `POST /games/`. Для «Каркассона» можно указать жанр «Стратегия», описание «Настольная игра с тайлами», `min_players: 2`, `max_players: 5`, `min_age: 7` и `rental_price: "350.00"`. Вызовите `POST /games/{game_id}/copies`, укажите уникальный `inventory_number` и `condition`. Сохраните `id` экземпляра.
3. Вызовите `POST /bookings/` с `user_id`, `game_copy_id`, сегодняшней датой и датой через два дня в полях `start_date` и `end_date` (формат `ГГГГ-ММ-ДД`). Ожидаемая стоимость — 700 ₽. Повторная заявка на те же даты вернёт HTTP 409.
4. По полученному `booking_id` вызовите `POST /payments/from-booking/{booking_id}` с `payment_method` и `POST /rentals/from-booking/{booking_id}`. Проверьте статусы `paid` и `issued`. Для возврата игры вызовите `PATCH /rentals/{rental_id}/return` с полем `condition`.
5. Вызовите `POST /payments/{payment_id}/refunds` с `amount: "100.00"` и `reason`. Проверьте, что запрос на возврат ещё 601 ₽ вернёт HTTP 409. После возврата оставшихся 600 ₽ статус платежа должен быть `refunded`.
6. Перезапустите каталог и повторите `GET /games/{game_id}`. Запись сохранится в `data/catalog.db`.

Учебный запуск рассчитан на локальный доступ. Маршруты доступны через Swagger без входа и проверки ролей. Платежи и возвраты моделируются локальными записями с идентификаторами `demo-…`. Межсервисные операции используют HTTP-проверки и отдельные транзакции SQLite, поэтому одновременные изменения в разных сервисах требуют дополнительной координации.
