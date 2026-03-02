# Как развернуть CAD Dashboard

Дашборд — это **статический сайт** (HTML/CSS/JS). Данные уже встроены в `dashboard/js/dashboard-data.js`. Развернуть можно на любом хостинге статики.

**Важно:** в качестве корня сайта должна быть папка **`dashboard`** (в ней лежат `index.html`, `css/`, `js/`).

---

## 1. GitHub Pages (бесплатно)

1. Залить репозиторий на GitHub (если ещё не залит).
2. **Settings** → **Pages** → Source: **Deploy from a branch**.
3. Branch: `main` (или `master`), папка: **`/ (root)`** — не подойдёт, потому что корень репо не совпадает с дашбордом.

   **Вариант А:** в настройках Pages указать **Custom action** и в workflow указать папку `dashboard` как root (см. ниже).

   **Вариант Б:** создать отдельный репозиторий только с содержимым папки `dashboard` и включить Pages для него — тогда корень = дашборд.

   **Вариант В (рекомендуется):** использовать GitHub Actions. В корне репо создать `.github/workflows/pages.yml`:

```yaml
name: Deploy to GitHub Pages
on:
  push:
    branches: [main]
permissions:
  contents: read
  pages: write
  id-token: write
jobs:
  deploy:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Setup Pages
        uses: actions/configure-pages@v4
      - name: Upload dashboard as site
        uses: actions/upload-pages-artifact@v3
        with:
          path: 'dashboard'
      - name: Deploy
        uses: actions/deploy-pages@v4
```

В **Settings → Pages** выбрать: Source = **GitHub Actions**. После push в `main` сайт появится по адресу `https://<username>.github.io/<repo>/`.

---

## 2. Netlify (бесплатно, очень просто)

1. Зайти на [netlify.com](https://www.netlify.com) и залогиниться (можно через GitHub).
2. **Add new site** → **Import an existing project** → подключить репозиторий с cad-dashboard.
3. В настройках сборки указать:
   - **Base directory:** оставить пустым
   - **Publish directory:** `dashboard`
   - **Build command:** оставить пустым (сборки нет).
4. Нажать **Deploy**. Сайт получит адрес вида `https://random-name.netlify.app`.

Через **Drag and drop**: папку `dashboard` перетащить в [app.netlify.com/drop](https://app.netlify.com/drop) — сайт поднимется за минуту.

---

## 3. Vercel (бесплатно)

1. Зайти на [vercel.com](https://vercel.com), подключить GitHub.
2. **Add New** → **Project** → выбрать репозиторий с cad-dashboard.
3. В настройках:
   - **Root Directory:** оставить `.` или выбрать корень репо.
   - **Output Directory** (или в **Override**): `dashboard`
4. **Deploy**. Сайт будет по адресу `https://project-name.vercel.app`.

---

## 4. Локальный запуск (чтобы просто посмотреть)

- **Вариант А:** открыть в браузере файл `dashboard/index.html` (двойной клик). Может не всё работать из-за ограничений `file://`.
- **Вариант Б (надёжнее):** поднять простой HTTP-сервер из корня репо:

```bash
cd /path/to/cad-dashboard-main
python3 -m http.server 8000
```

Затем в браузере открыть: **http://localhost:8000/dashboard/**

Или из папки dashboard:

```bash
cd /path/to/cad-dashboard-main/dashboard
python3 -m http.server 8080
```

Открыть **http://localhost:8080/**

---

## Обновление данных

Данные дашборда лежат в `dashboard/js/dashboard-data.js`. Чтобы обновить цифры:

1. Запустить скрипты в `scripts/` (например, `enrich_data.py`), чтобы пересобрать данные.
2. Сгенерированный вывод скрипта нужно записать в `dashboard/js/dashboard-data.js` (или скрипт уже пишет туда — проверь README в репо).
3. Закоммитить изменения и сделать push — Netlify/Vercel/GitHub Pages обновят сайт автоматически.
