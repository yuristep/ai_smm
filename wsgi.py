"""
WSGI entry point для PythonAnywhere и других WSGI серверов.
"""
import sys
from pathlib import Path

# Добавляем путь к проекту в sys.path
project_path = Path(__file__).parent
if str(project_path) not in sys.path:
    sys.path.insert(0, str(project_path))

from app import create_app

# Создаем приложение
application = create_app()

if __name__ == "__main__":
    application.run()

