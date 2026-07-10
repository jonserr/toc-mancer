"""Default limits used by the compiler."""

from tocmancer import __version__

DEFAULT_MAX_PAGES = 300
DEFAULT_DELAY_SECONDS = 0.25
DEFAULT_TIMEOUT_SECONDS = 20.0
CONFIDENCE_THRESHOLD = 0.80
USER_AGENT = f"tocmancer/{__version__} (documentation compiler)"

MIN_EXTRACTED_CHARS_PER_PAGE = 200
PARTIAL_FAILURE_THRESHOLD = 0.25
