import logging
import sys
import os
from dotenv import load_dotenv

load_dotenv()
logging.basicConfig(
	level=os.environ.get("LOG_LEVEL", "INFO"),
	format="%(asctime)s %(levelname)s %(name)s: %(message)s",
	stream=sys.stdout,
)