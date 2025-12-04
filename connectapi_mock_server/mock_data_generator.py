"""
Generador de datos mock y estructura de carpetas
Crea archivos JSON organizados por funcionalidad/servicio
"""

import json
import os
from pathlib import Path
from datetime import datetime, timedelta
import random
import secrets
import sys
from pathlib import Path

# Agregar el directorio del módulo al path
sys.path.insert(0, str(Path(__file__).parent))

from mock_data import (
    generate_mock_users, generate_mock_groups, generate_mock_profiles,
    generate_mock_login_tokens, generate_mock_recordings,
    generate_mock_compliance_recordings, generate_mock_playback_sessions,
    generate_mock_archives, generate_mock_events
)


# Estructura de carpetas por funcionalidad
MOCK_DATA_STRUCTURE = {
    'login': {
        'description': 'Login Service - Tokens y sesiones de autenticación',
        'files': {
            'tokens.json': generate_mock_login_tokens
        }
    },
    'user_administration': {
        'description': 'User Administration Service - Usuarios, grupos y perfiles',
        'files': {
            'users.json': generate_mock_users,
            'groups.json': generate_mock_groups,
            'profiles.json': generate_mock_profiles
        }
    },
    'user_data_discovery': {
        'description': 'User Data Discovery Service - Información de usuarios',
        'files': {
            'user_info.json': lambda: generate_mock_users()  # Reutiliza usuarios
        }
    },
    'call_discovery': {
        'description': 'Call Discovery Service - Llamadas e interacciones',
        'files': {
            'interactions.json': None  # Se genera desde archivos de audio
        }
    },
    'recording_control': {
        'description': 'Recording Control Service - Control de grabaciones',
        'files': {
            'recordings.json': generate_mock_recordings
        }
    },
    'compliance_recording': {
        'description': 'Compliance Recording Control Service - Grabaciones de compliance',
        'files': {
            'compliance_recordings.json': generate_mock_compliance_recordings
        }
    },
    'playback': {
        'description': 'Playback Service - Sesiones de reproducción',
        'files': {
            'playback_sessions.json': generate_mock_playback_sessions
        }
    },
    'archiving': {
        'description': 'Archiving Service - Archivos archivados',
        'files': {
            'archives.json': generate_mock_archives
        }
    },
    'events': {
        'description': 'Events Service - Eventos del sistema',
        'files': {
            'events.json': generate_mock_events
        }
    }
}


def create_mock_data_structure(base_path: Path):
    """
    Crea la estructura de carpetas y archivos de datos mock
    """
    mock_data_dir = base_path / 'mock_data'
    mock_data_dir.mkdir(exist_ok=True)
    
    print(f"Creando estructura de datos mock en: {mock_data_dir}")
    print("=" * 70)
    
    # Crear README en la raíz
    readme_content = """# Datos Mock de ConnectAPI

Esta carpeta contiene los datos mock organizados por funcionalidad/servicio.

## Estructura

```
mock_data/
├── login/                    # Login Service
├── user_administration/      # User Administration Service
├── user_data_discovery/      # User Data Discovery Service
├── call_discovery/           # Call Discovery Service (generado desde audios/)
├── recording_control/        # Recording Control Service
├── compliance_recording/      # Compliance Recording Control Service
├── playback/                 # Playback Service
├── archiving/                # Archiving Service
└── events/                   # Events Service
```

## Uso

Los datos se generan automáticamente al iniciar el servidor mock si no existen.
Para regenerar los datos, elimina los archivos JSON correspondientes.

## Formato

Todos los archivos están en formato JSON y contienen arrays de objetos mock.
"""
    
    with open(mock_data_dir / 'README.md', 'w', encoding='utf-8') as f:
        f.write(readme_content)
    
    # Crear carpetas y archivos para cada servicio
    for service_name, service_info in MOCK_DATA_STRUCTURE.items():
        service_dir = mock_data_dir / service_name
        service_dir.mkdir(exist_ok=True)
        
        print(f"\n📁 {service_name}/")
        print(f"   {service_info['description']}")
        
        # Crear README para cada servicio
        service_readme = f"# {service_info['description']}\n\n"
        service_readme += "Este directorio contiene los datos mock para este servicio.\n\n"
        service_readme += "## Archivos\n\n"
        
        for filename, generator_func in service_info['files'].items():
            file_path = service_dir / filename
            
            if generator_func is None:
                # Archivo que se genera dinámicamente (como interactions.json)
                print(f"   [WARNING] {filename} - Se genera dinámicamente")
                service_readme += f"- `{filename}`: Generado dinámicamente desde archivos de audio\n"
            else:
                # Generar datos y guardar
                print(f"   [OK] {filename}")
                data = generator_func()
                
                with open(file_path, 'w', encoding='utf-8') as f:
                    json.dump(data, f, indent=2, ensure_ascii=False, default=str)
                
                service_readme += f"- `{filename}`: {len(data)} registros mock\n"
        
        # Guardar README del servicio
        with open(service_dir / 'README.md', 'w', encoding='utf-8') as f:
            f.write(service_readme)
    
    print("\n" + "=" * 70)
    print(f"[OK] Estructura de datos mock creada exitosamente")
    print(f"  Ubicación: {mock_data_dir}")
    print("=" * 70)
    
    return mock_data_dir


if __name__ == '__main__':
    # Obtener el directorio base (donde está este script)
    base_path = Path(__file__).parent.parent
    create_mock_data_structure(base_path)

