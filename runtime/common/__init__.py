"""Recipe-side shared modules; extends runtime.common across core and recipe roots."""
from pkgutil import extend_path

__path__ = extend_path(__path__, __name__)
