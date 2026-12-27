"""MicroPython driver for the YINMIK BLE-9908 water quality meter (ESP32)."""
# One file at a time, from the simplest: nested imports use more stack and RAM on the board.
from .frame import Reading
from . import link
from .meter import BLE9908

__version__ = '0.1.0'
