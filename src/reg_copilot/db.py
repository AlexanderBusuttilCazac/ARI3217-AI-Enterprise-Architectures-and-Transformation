import logging
import os
import psycopg


logger = logging.getLogger(__name__)

_INSERT_SQL = """
    INSERT INTO predictions (question, as_of, text_version, basis, model_version)
    VALUES (%s, %s, %s, %s, %s)
"""

def save_prediction(question, as_of, text_version, basis, model_version):
    url = os.environ.get("DATABASE_URL")
    if not url:
        logger.debug("DATABASE_URL not set; answer not stored")
        return

    try:
        with psycopg.connect(url) as conn:
            conn.execute(_INSERT_SQL, (question, as_of, text_version, basis, model_version))
    except psycopg.Error:
        logger.exception("Could not store the answer")
