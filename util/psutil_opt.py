"""psutil is optional (pip install psutil). `from util.psutil_opt import psutil` gives the module, or None when it is not installed."""

try:
    import psutil
except ImportError:
    psutil = None
