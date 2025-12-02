"""
ConnectAPI Module - Módulo aislado para interactuar con Nice ConnectAPI
"""

from .client import ConnectAPIClient
from .config import load_config, ConnectAPIConfig
from .singlestore_db import SingleStoreDB

__version__ = "1.0.0"
__all__ = ["ConnectAPIClient", "load_config", "ConnectAPIConfig", "SingleStoreDB"]


