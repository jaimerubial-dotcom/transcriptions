"""Script simple para crear un audio de prueba"""
import sys
import os

# Forzar salida inmediata
sys.stdout.reconfigure(encoding='utf-8') if hasattr(sys.stdout, 'reconfigure') else None

print("=== Generador de Audios Bancarios ===")
print()

# Verificar gTTS
try:
    from gtts import gTTS
    print("✓ gTTS disponible")
except ImportError:
    print("✗ gTTS no disponible, instalando...")
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "gtts", "-q"])
    from gtts import gTTS
    print("✓ gTTS instalado")

from pathlib import Path

# Crear carpeta
audios_dir = Path("audios")
audios_dir.mkdir(exist_ok=True)
print(f"✓ Carpeta: {audios_dir.absolute()}")
print()

# Crear un archivo de prueba
print("Generando archivo de prueba...")
test_text = "Hello, this is a test audio file for the bank conversation system."
test_file = audios_dir / "test_audio.mp3"

try:
    tts = gTTS(text=test_text, lang='en', slow=False)
    tts.save(str(test_file))
    print(f"✓ Archivo MP3 creado: {test_file.name}")
    
    if test_file.exists():
        size_kb = test_file.stat().st_size / 1024
        print(f"  Tamaño: {size_kb:.1f} KB")
        
        # Renombrar a MP4
        mp4_file = test_file.with_suffix('.mp4')
        test_file.rename(mp4_file)
        print(f"✓ Renombrado a MP4: {mp4_file.name}")
        print()
        print("✓ ¡Archivo de prueba creado exitosamente!")
        print(f"  Ubicación: {mp4_file.absolute()}")
    else:
        print("✗ Error: El archivo no se creó")
        
except Exception as e:
    print(f"✗ Error: {e}")
    import traceback
    traceback.print_exc()

print()
print("Si este archivo se creó correctamente, puedes ejecutar:")
print("  python generate_audios_improved.py")
print("para generar todos los archivos de conversaciones bancarias.")

