# Шаг 1 — Залить код на свой GitHub

## 1.1. Создать пустой репозиторий

1. Зайди на [github.com](https://github.com), войди в аккаунт.
2. Нажми **+** в правом верхнем углу → **New repository**.
3. Заполни:
   - **Repository name:** например `cad-dashboard`.
   - **Public**.
   - **Не добавляй** README, .gitignore и лицензию — репозиторий должен быть пустым.
4. Нажми **Create repository**.

Скопируй URL репозитория (например: `https://github.com/ТВОЙ_ЛОГИН/cad-dashboard.git`).

---

## 1.2. Залить код с компьютера

Открой **Терминал** (или встроенный терминал в Cursor) и выполни команды по порядку. В предпоследней команде замени `https://github.com/ТВОЙ_ЛОГИН/cad-dashboard.git` на свой URL.

```bash
cd "/Users/dmitriinovikov/Downloads/HUBSPOT - ANALYTICS/cad-dashboard-main"

git init
git add .
git commit -m "Initial commit: CAD dashboard"
git branch -M main
git remote add origin https://github.com/ТВОЙ_ЛОГИН/cad-dashboard.git
git push -u origin main
```

При `git push` потребуется авторизация. Если запросят пароль — используй [Personal Access Token](https://github.com/settings/tokens) (создай токен с правом `repo`) вместо пароля от аккаунта.

Готово: код лежит в твоём репозитории на GitHub.

---

# Шаг 2 — Развернуть дашборд (сделать сайт)

## 2.1. Включить GitHub Pages

1. Открой свой репозиторий на GitHub (например `github.com/ТВОЙ_ЛОГИН/cad-dashboard`).
2. Вверху нажми **Settings**.
3. В левом меню выбери **Pages** (раздел "Code and automation").
4. В блоке **Build and deployment**:
   - в поле **Source** выбери **GitHub Actions**.
5. Ничего больше не меняй — в проекте уже есть workflow для публикации папки `dashboard`.

## 2.2. Дождаться публикации

- После первого push (из шага 1) GitHub сам запустит сборку.
- Статус смотри во вкладке **Actions** в репозитории (должен быть зелёный значок).
- Публикация обычно занимает 1–2 минуты.

## 2.3. Открыть дашборд

Сайт будет доступен по адресу:

**https://ТВОЙ_ЛОГИН.github.io/ИМЯ_РЕПО/**

Пример: если логин `dmitriinovikov` и репозиторий `cad-dashboard`, то ссылка:

**https://dmitriinovikov.github.io/cad-dashboard/**

Открой её в браузере — дашборд должен загрузиться.

---

## Обновления потом

Когда изменишь код или данные и захочешь обновить сайт:

```bash
cd "/Users/dmitriinovikov/Downloads/HUBSPOT - ANALYTICS/cad-dashboard-main"
git add .
git commit -m "Обновление данных"
git push
```

После `git push` GitHub Actions снова задеплоит дашборд, сайт обновится через 1–2 минуты.
