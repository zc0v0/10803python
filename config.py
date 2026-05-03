import os
from datetime import timedelta

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'online-education-secret-key-2024'
    
    basedir = os.path.abspath(os.path.dirname(__file__))
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'sqlite:///' + os.path.join(basedir, 'education_system.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    UPLOAD_FOLDER = os.path.join(basedir, 'uploads')
    MAX_CONTENT_LENGTH = 500 * 1024 * 1024
    
    PERMANENT_SESSION_LIFETIME = timedelta(hours=8)
    
    CHEATING_DETECTION = {
        'SCREEN_SWITCH_THRESHOLD': 1,
        'INACTIVITY_TIMEOUT': 60,
        'ANOMALY_ANSWER_TIME': 2,
        'MAX_SCREEN_SWITCHES': 3,
        'ALERT_COOLDOWN': 10
    }
    
    VIDEO_PLAYBACK = {
        'PROGRESS_UPDATE_INTERVAL': 5,
        'COMPLETION_THRESHOLD': 90
    }

class DevelopmentConfig(Config):
    DEBUG = True

class ProductionConfig(Config):
    DEBUG = False

config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}
