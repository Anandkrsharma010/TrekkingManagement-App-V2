import os

class Config:
    # Flask secret keys for sessions and JWT authentication
    SECRET_KEY = os.environ.get('SECRET_KEY', 'mad2_trekking_secret_key_2026')
    JWT_SECRET_KEY = os.environ.get('JWT_SECRET_KEY', 'mad2_jwt_auth_secret_key')
    
    # Base directory and SQLite database path
    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    SQLALCHEMY_DATABASE_URI = 'sqlite:///' + os.path.join(BASE_DIR, 'database.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    # Redis configuration for API caching
    CACHE_TYPE = 'RedisCache'
    CACHE_REDIS_HOST = 'localhost'
    CACHE_REDIS_PORT = 6379
    CACHE_REDIS_DB = 0
    CACHE_DEFAULT_TIMEOUT = 300
    
    # Redis URLs for Celery broker and result backend
    CELERY_BROKER_URL = 'redis://localhost:6379/1'
    CELERY_RESULT_BACKEND = 'redis://localhost:6379/2'
    
    # Output directory for generated CSV exports and HTML reports
    EXPORT_DIR = os.path.join(BASE_DIR, 'exports')
