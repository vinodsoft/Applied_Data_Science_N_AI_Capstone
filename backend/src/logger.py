import logging
from logging.handlers import TimedRotatingFileHandler
from pathlib import Path
from src.config import settings

def getLogger(logger_name: str, log_filename: str):
    
    logger = logging.getLogger(logger_name)
    logger.setLevel(logging.INFO)

    if not logger.handlers:
        log_path = settings.LOG_DIR / log_filename
        log_path.parent.mkdir(parents=True, exist_ok=True)

        file_handler = TimedRotatingFileHandler(
            filename=log_path,
            when="midnight",
            interval=1,
            backupCount=2,
            encoding="utf-8"
        )
        file_handler.setLevel(logging.INFO)        
        formatter = logging.Formatter("%(asctime)s - %(levelname)s - %(name)s - %(message)s")
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
        
    return logger
