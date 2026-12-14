# CardVision

Локальный прототип сайта с регистрацией, входом, SQLite, CSRF и предпросмотром изображений. Ноутбук обучения не изменён. Распознавание отключено до подключения собственного checkpoint.

## Запуск в PowerShell

```powershell
python -m pip install -r requirements.txt
$env:SECRET_KEY = (python -c "import secrets; print(secrets.token_hex(32))")
python app.py
```

Откройте http://127.0.0.1:5000. База создаётся в instance/users.db и исключена из Git. Для публичного запуска необходимы HTTPS, HTTPS_ONLY=1, постоянный секрет, постоянное хранилище, ограничение попыток входа и production WSGI-сервер. Не используйте встроенный сервер Flask в интернете.
