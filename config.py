import os
from dotenv import load_dotenv

load_dotenv()

class Config:   
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
    OPENAI_MODEL = os.getenv("OPENAI_MODEL")

    REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")


    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", "sqlite:///clinics.db")
    FB_VERIFY_TOKEN = os.getenv("FB_VERIFY_TOKEN", "")
    FB_API_VERSION = os.getenv("FB_API_VERSION", "v19.0")
    WEBHOOK_THREAD_POOL_SIZE = int(os.getenv("WEBHOOK_THREAD_POOL_SIZE", "10"))



    # Flask Security
    SECRET_KEY = os.getenv("SECRET_KEY")
    
    # MySQL Database Configuration
    MYSQL_USER = os.getenv("MYSQL_USER")
    MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD")
    MYSQL_HOST = os.getenv("MYSQL_HOST")
    MYSQL_PORT = os.getenv("MYSQL_PORT")
    MYSQL_DB = os.getenv("MYSQL_DB")

    # Full Database URI (Default to MySQL with PyMySQL driver and utf8mb4 for Arabic support)
    SQLALCHEMY_DATABASE_URI = os.getenv( "DATABASE_URL", f"mysql+pymysql://{MYSQL_USER}:{MYSQL_PASSWORD}@{MYSQL_HOST}:{MYSQL_PORT}/{MYSQL_DB}?charset=utf8mb4"
)

    HOSPITAL_API_URL = os.getenv("HOSPITAL_API_URL", "https://rehabeg.clinic/api/v1")
    HOSPITAL_EMAIL = os.getenv("HOSPITAL_EMAIL", "")
    HOSPITAL_PASSWORD = os.getenv("HOSPITAL_PASSWORD", "")