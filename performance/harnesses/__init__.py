"""Performance harnesses; extends performance.harnesses across core and recipe roots."""
from pkgutil import extend_path

__path__ = extend_path(__path__, __name__)
