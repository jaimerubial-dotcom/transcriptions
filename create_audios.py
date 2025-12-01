"""
Script simplificado para generar audios MP4 de conversaciones bancarias
"""
import sys
from pathlib import Path

# Instalar dependencias si es necesario
try:
    from gtts import gTTS
except ImportError:
    print("Instalando gTTS...")
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "gtts", "-q"])
    from gtts import gTTS

# Crear carpeta audios
audios_dir = Path("audios")
audios_dir.mkdir(exist_ok=True)
print(f"Carpeta audios: {audios_dir.absolute()}\n")

# Transcripciones de ejemplo (versión reducida para prueba)
conversations = [
    {
        "category": "onboarding",
        "lang": "en",
        "title": "New_Client_Onboarding_Investment",
        "text": "Banker: Good morning, thank you for choosing our bank. My name is Sarah. Client: Hi Sarah, I'm interested in opening an investment account. Banker: Excellent! We have several investment account options. What's your full name? Client: My name is Michael Johnson. Banker: Thank you, Michael. Do you have a government-issued ID? Client: Yes, I have my driver's license. Banker: Perfect. Your account will be set up within 24 hours."
    },
    {
        "category": "onboarding",
        "lang": "es",
        "title": "Onboarding_Nuevo_Cliente_Ahorros",
        "text": "Banquero: Buenos días, bienvenido a nuestro banco. Soy Carlos. Cliente: Hola, estoy interesado en abrir una cuenta de ahorros. Banquero: Excelente decisión. ¿Cuál es su nombre completo? Cliente: Mi nombre es Juan Pérez. Banquero: Mucho gusto, Juan. ¿Tiene una identificación oficial? Cliente: Sí, aquí está mi cédula. Banquero: Perfecto. Su cuenta estará activa de inmediato."
    }
]

print("Generando archivos de audio...\n")

for i, conv in enumerate(conversations, 1):
    filename = f"{conv['category']}_{conv['lang']}_{i:02d}_{conv['title']}.mp4"
    filepath = audios_dir / filename
    
    print(f"[{i}/{len(conversations)}] Generando: {filename}")
    
    try:
        # Generar MP3 primero
        mp3_path = filepath.with_suffix('.mp3')
        tts = gTTS(text=conv['text'], lang='en' if conv['lang'] == 'en' else 'es', slow=False)
        tts.save(str(mp3_path))
        
        # Renombrar a MP4 (compatible con la mayoría de reproductores)
        if mp3_path.exists():
            mp3_path.rename(filepath)
            size_kb = filepath.stat().st_size / 1024
            print(f"  ✓ Creado: {filename} ({size_kb:.1f} KB)")
        else:
            print(f"  ✗ Error al crear archivo")
            
    except Exception as e:
        print(f"  ✗ Error: {e}")

print(f"\n✓ Proceso completado. Archivos en: {audios_dir.absolute()}")

