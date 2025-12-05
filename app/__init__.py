import os
from pathlib import Path
from flask import Flask, redirect, url_for
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from flask_wtf.csrf import CSRFProtect

db = SQLAlchemy()
bcrypt = Bcrypt()
csrf = CSRFProtect()


def create_app():
    app = Flask(__name__)
    
    # SECRET_KEY из переменной окружения
    app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-secret-key-change-in-production')
    
    # CSRF защита (Flask-WTF)
    app.config['WTF_CSRF_ENABLED'] = True
    app.config['WTF_CSRF_TIME_LIMIT'] = None
    
    # Путь к БД в instance/
    instance_path = Path('instance')
    instance_path.mkdir(exist_ok=True)
    db_path = instance_path / 'site.db'
    # Используем абсолютный путь для SQLite
    app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{db_path.resolve()}'
    
    db.init_app(app)
    bcrypt.init_app(app)
    csrf.init_app(app)

    from app.auth import auth_bp
    from app.smm import smm_bp

    app.register_blueprint(auth_bp, url_prefix='/auth')
    app.register_blueprint(smm_bp, url_prefix='/smm')

    @app.route('/')
    def index():
        return redirect(url_for('smm.dashboard'))
    
    # Jinja2 фильтр для конвертации timestamp в дату
    @app.template_filter('timestamp_to_date')
    def timestamp_to_date_filter(timestamp):
        """Конвертирует Unix timestamp в читаемую дату"""
        from datetime import datetime
        try:
            return datetime.fromtimestamp(int(timestamp)).strftime('%Y-%m-%d %H:%M')
        except (ValueError, TypeError, OSError):
            return 'N/A'

    with app.app_context():
        db.create_all()

    return app
