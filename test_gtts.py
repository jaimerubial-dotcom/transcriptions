"""Test simple de gTTS"""
import sys
sys.stdout.write("Iniciando test de gTTS...\n")
sys.stdout.flush()

try:
    from gtts import gTTS
    print("✓ gTTS importado correctamente")
    
    from pathlib import Path
    test_dir = Path("audios")
    test_dir.mkdir(exist_ok=True)
    
    print("Generando archivo de prueba...")
    tts = gTTS(text="Hello, this is a test audio file.", lang='en', slow=False)
    test_file = test_dir / "test_audio.mp3"
    tts.save(str(test_file))
    
    if test_file.exists():
        size = test_file.stat().st_size
        print(f"✓ Archivo creado: {test_file} ({size} bytes)")
        
        # Renombrar a MP4
        mp4_file = test_file.with_suffix('.mp4')
        test_file.rename(mp4_file)
        print(f"✓ Renombrado a: {mp4_file}")
    else:
        print("✗ No se pudo crear el archivo")
        
except ImportError as e:
    print(f"✗ Error importando gTTS: {e}")
    print("Instalando gTTS...")
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "gtts"])
    print("✓ gTTS instalado, por favor ejecuta el script de nuevo")
except Exception as e:
    print(f"✗ Error: {e}")
    import traceback
    traceback.print_exc()

