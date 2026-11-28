from typing import Literal


ImageField = Literal["reproduction_steps", "expected_result", "actual_result"]
MAX_IMAGES = 9
MAX_IMAGE_BYTES = 2 * 1024 * 1024
MAX_ENCODED_IMAGE_LENGTH = 4 * ((MAX_IMAGE_BYTES + 2) // 3)
