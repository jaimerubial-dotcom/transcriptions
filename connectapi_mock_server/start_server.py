#!/usr/bin/env python3
"""
Script para iniciar el servidor mock de ConnectAPI
"""

import sys
from pathlib import Path

# Agregar el directorio padre al path
sys.path.insert(0, str(Path(__file__).parent.parent))

from connectapi_mock_server.app import app

if __name__ == '__main__':
    print("Iniciando ConnectAPI Mock Server...")
    print("Presiona Ctrl+C para detener el servidor")
    app.run(debug=True, host='0.0.0.0', port=5000)



