# Игровая полка

Учебный проект для аренды настольных игр.

## Запуск с нуля

1. Установите Git и Docker Desktop. Запустите Docker Desktop в режиме Linux-контейнеров. Порты 8101–8105 должны быть свободны.
2. Откройте PowerShell и выполните:

   ```powershell
   git clone --branch practice-12-docker https://github.com/mcaksyo/web-technology.git
   cd web-technology
   docker compose -f lr2/compose.yaml up --build -d
   ```

3. Откройте [«Игровую полку»](http://127.0.0.1:8102/ui/). Список игр при первом запуске пуст. Добавьте игру через «Управление» → «Добавить игру», затем создайте профиль в разделе «Профиль», чтобы оформить бронь.

[Swagger каталога](http://127.0.0.1:8102/docs). Файлы SQLite создаются автоматически в `lr2/data/`.

Для остановки из папки проекта выполните `docker compose -f lr2/compose.yaml down`. Данные сохранятся.
