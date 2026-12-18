# PaletteVault API — серверная часть курсовой работы

REST API для управления коллекцией цветовых палитр (**вариант 32: Коллекция цветовых палитр**).  
Выполнила: **Комарова К. И.**, группа **А-17-24** (`komarovaksyusha-arch`).

## Возможности

- CRUD-операции с цветовыми палитрами (`GET`, `POST`, `PUT`, `PATCH`, `DELETE /api/palettes`).
- Валидация и нормализация HEX-кодов (`#abc` -> `#AABBCC`), от 2 до 8 цветов в палитре.
- Фильтрация по категории, избранному и тегу, поиск по тексту и HEX-коду, сортировка (`newest`, `oldest`, `name`, `likes`).
- Лайки (`POST /api/palettes/{id}/like`) и переключение избранного (`POST /api/palettes/{id}/favorite`).
- Экспорт палитры в CSS-переменные или JSON (`GET /api/palettes/{id}/export?format=css|json`).
- Проверка контрастности цветов по стандарту WCAG 2.1 (`GET /api/contrast?fg=#FFFFFF&bg=#0F172A`).
- Статистика коллекции (`GET /api/stats`) и список категорий (`GET /api/categories`).
- Проверка состояния сервиса (`GET /health`) и встроенная документация Swagger UI (`/docs`, `/openapi.yaml`).
- Поддержка CORS для работы с веб-интерфейсом из GitHub Pages (Лабораторная работа 4).

## Документация OpenAPI

- GitHub Pages: `https://komarovaksyusha-arch.github.io/devops-coursework-server/`
- Локально при запущенном сервере: `http://localhost:8000/docs`

## Docker-образ

```bash
docker pull ghcr.io/komarovaksyusha-arch/devops-coursework-server:latest
docker run -d --name palettevault-api -p 8000:8000 ghcr.io/komarovaksyusha-arch/devops-coursework-server:latest
```

### Локальная сборка образа

```bash
docker build -t palettevault-api .
docker run -d --name palettevault-api -p 8000:8000 palettevault-api
```

## Локальный запуск и тесты

```bash
pip install -r requirements.txt
python -m unittest discover -s tests -v
python -m app.main
```

После запуска API доступен на `http://localhost:8000`, Swagger UI — на `http://localhost:8000/docs`.

## Настройка репозитория GitHub

1. В разделе **Settings → Pages → Build and deployment → Source** выберите **GitHub Actions**.
2. В разделе **Settings → Actions → General → Workflow permissions** включите **Read and write permissions**.
3. После первой публикации пакета в **Packages → devops-coursework-server → Package settings → Change visibility** выберите **Public**, чтобы образ скачивался из `ghcr.io` без авторизации.
4. На главной странице репозитория в блоке **About** укажите сайт с документацией: `https://komarovaksyusha-arch.github.io/devops-coursework-server/`.
