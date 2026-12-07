# Gutierrez

Поисковик для Pydroid 3: мгновенные результаты поиска прямо в приложении + быстрый поиск в Google, YouTube и Wikipedia с открытием в браузере Android.

## Возможности

- **Свой поиск** — результаты через DuckDuckGo Instant Answer API (без ключей и регистрации): выдержка по теме + список связанных ссылок
- **Быстрые движки** — кнопки Google / YouTube / Wikipedia открывают запрос в браузере одним тапом
- **Ссылки и URL** — если ввести адрес (`https://...`), Gutierrez сразу откроет его в браузере
- **Тёмная тема**, все цвета и движки настраиваются в `config.json`

## Установка

1. Установи [Pydroid 3](https://play.google.com/store/apps/details?id=ru.iiec.pydroid3).
2. Скачай `gutierrez.py` и `config.json` в одну папку на телефоне.
3. Открой `gutierrez.py` в Pydroid 3 и запусти.

## Как пользоваться

1. Введи запрос и нажми 🔍 или Enter — результаты появятся в списке.
2. Двойной тап по результату (или кнопка «Открыть») — открытие ссылки в браузере.
3. Кнопки Google / YouTube / Wikipedia — поиск запроса в соответствующем сервисе.

## Настройка config.json

```json
"search": {
    "default_engine": "gutierrez",
    "results_limit": 15,
    "timeout_sec": 10
},
"engines": {
    "gutierrez": "https://api.duckduckgo.com/?q={query}&format=json&no_html=1&skip_disambig=1",
    "google": "https://www.google.com/search?q={query}"
}
```

Движок работает по шаблону URL с `{query}` — можно добавить любой сайт с поиском по GET-параметру, например:

```json
"github": "https://github.com/search?q={query}"
```

Кнопка для него появится автоматически.

## Ограничения

- DuckDuckGo Instant Answer API отдаёт справочные данные (вики-выдержки и связанные темы), а не полную веб-выдачу как у поисковой страницы — для обычного веб-поиска используй кнопку Google.
- На Android открытие ссылок идёт через системный браузер (pyjnius), на ПК — через `webbrowser`.
