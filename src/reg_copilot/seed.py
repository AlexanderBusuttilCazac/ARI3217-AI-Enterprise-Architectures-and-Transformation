import random
import numpy as np

from reg_copilot.config import config


random.seed(config["seed"])
np.random.seed(config["seed"])