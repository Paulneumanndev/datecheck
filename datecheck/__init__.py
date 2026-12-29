"""datecheck: find wrong weekdays, impossible dates, ages that do not add up and dates without a source."""
from .core import Date, Finding, Report, check, extract

__all__ = ["Date", "Finding", "Report", "check", "extract"]
__version__ = "0.1.0"
