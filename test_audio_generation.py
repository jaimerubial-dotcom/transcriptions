"""Script de prueba para verificar la generación de audio"""
import sys
from pathlib import Path

# Verificar dependencias
try:
    from gtts import gTTS
    print("✓ gTTS instalado")
except ImportError:
    print("✗ gTTS no instalado")
    sys.exit(1)

# Verificar carpeta
audios_dir = Path("audios")
audios_dir.mkdir(exist_ok=True)
print(f"✓ Carpeta audios creada/verificada: {audios_dir.absolute()}")

# Prueba simple
print("\nProbando generación de audio...")
test_text = "Hello, this is a test audio file."
test_file = audios_dir / "test.mp3"

try:
    tts = gTTS(text=test_text, lang='en', slow=False)
    tts.save(str(test_file))
    if test_file.exists():
        print(f"✓ Audio de prueba creado: {test_file}")
        print(f"  Tamaño: {test_file.stat().st_size} bytes")
    else:
        print("✗ No se pudo crear el archivo")
except Exception as e:
    print(f"✗ Error: {e}")
    import traceback
    traceback.print_exc()

