"""JSON Extract Guard: rule-based extraction to schema-validated JSON with a validate-and-repair loop."""
from .repair import run
from .schema import SCHEMAS, check, validate
from .extract import detect_kind

__all__ = ["run", "check", "validate", "SCHEMAS", "detect_kind"]
__version__ = "1.0.0"
