"""
Файл для запуска Flask веб-приложения.

Для локальной разработки:
    python run.py

Для production используйте WSGI сервер (gunicorn, uwsgi) или wsgi.py для PythonAnywhere.
"""
import os
from app import create_app

app = create_app()

if __name__ == '__main__':
    # Определяем режим работы
    debug_mode = os.getenv('FLASK_DEBUG', 'False').lower() == 'true'
    
    # В production debug должен быть False
    app.run(
        debug=debug_mode,
        host=os.getenv('FLASK_HOST', '0.0.0.0'),
        port=int(os.getenv('FLASK_PORT', 5000))
    )

