# Overlay для Pydroid 3

Утилита для Pydroid 3: прицел по центру экрана, кнопки запуска приложений Android, счётчик FPS. Настройки — в `config.json`.

## Важно знать (ограничения Android)

- **Прицел рисуется только внутри этого приложения.** Android запрещает скриптам из Pydroid 3 рисовать поверх чужих окон — для этого нужно разрешение `SYSTEM_ALERT_WINDOW`, доступное только обычным установленным приложениям (например, MacroDroid / Tasker). Внутри игры прицел показать нельзя.
- **Глобальных горячих клавиш на Android нет.** Управление — кнопки на экране; если подключена физическая клавиатура, работают биндинги: `c` — прицел, `f` — FPS, `Esc` — выход, `F11` — фуллскрин.
- **FPS показывает скорость самого приложения**, а не игр. Измерить FPS чужой игры из Pydroid 3 без root невозможно.

## Установка

1. Установи [Pydroid 3](https://play.google.com/store/apps/details?id=ru.iiec.pydroid3).
2. Скопируй на телефон папку с `overlay.py` и `config.json`.
3. Открой `overlay.py` в Pydroid 3 и запусти.
4. Для кнопок запуска приложений pyjnius уже встроен в Pydroid 3 — ничего ставить не нужно.

## Настройка config.json

```json
"crosshair": {
    "enabled": true,
    "style": "cross",
    "size": 24,
    "gap": 6,
    "thickness": 2,
    "color": "#00FF00",
    "dot": true,
    "dot_size": 2
},
"fps": {
    "enabled": true,
    "update_ms": 500,
    "color": "#FFFFFF",
    "font_size": 16
},
"apps": [
    {"label": "YouTube", "package": "com.google.android.youtube"}
]
```

Имя пакета любого установленного приложения можно узнать так (в Pydroid 3):

```python
from jnius import autoclass
pm = autoclass("android.app.ActivityThread").currentApplication().getApplicationContext().getPackageManager()
for p in pm.getInstalledPackages(0):
    print(p.packageName)
```

## Если нужен настоящий поверх-экранный оверлей на Android

Это делается только отдельным приложением с разрешением «Поверх других окон». Готовые варианты без программирования: MacroDroid (отображение оверлея), Tasker, или из Google Play — приложения вида «crosshair overlay» (например, Crosshair X и аналоги). Своё приложение придётся собирать в APK (Android Studio, Kotlin, `TYPE_APPLICATION_OVERLAY`).
