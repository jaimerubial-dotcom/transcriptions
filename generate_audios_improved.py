"""
Script mejorado para generar audios MP4 de conversaciones bancarias
Con mejor manejo de errores y progreso visible
"""

import sys
import os
from pathlib import Path
from datetime import datetime

# Instalar dependencias si es necesario
try:
    from gtts import gTTS
    print("✓ gTTS disponible")
except ImportError:
    print("Instalando gTTS...")
    import subprocess
    subprocess.check_call([sys.executable, "-m", "pip", "install", "gtts", "-q"])
    from gtts import gTTS
    print("✓ gTTS instalado")

# Crear carpeta audios
output_dir = Path("audios")
output_dir.mkdir(exist_ok=True)
print(f"✓ Carpeta audios: {output_dir.absolute()}\n")

# Transcripciones de ejemplo (versión reducida para generar más rápido)
conversations = [
    # Onboarding - Inglés
    {"category": "onboarding", "lang": "en", "num": 1, 
     "title": "New_Client_Onboarding_Investment",
     "text": "Banker: Good morning, thank you for choosing our bank. My name is Sarah. Client: Hi Sarah, I'm interested in opening an investment account. Banker: Excellent! We have several investment account options. What's your full name? Client: My name is Michael Johnson. Banker: Thank you, Michael. Your account will be set up within 24 hours."},
    
    {"category": "onboarding", "lang": "en", "num": 2,
     "title": "New_Client_Onboarding_Business",
     "text": "Banker: Hello, welcome to First National Bank. I'm David. Client: Hi, I'm starting a new consulting business and need a business checking account. Banker: Congratulations! What's the legal name of your business? Client: It's called Tech Solutions Consulting LLC. Banker: Perfect. I'll help you set that up."},
    
    {"category": "onboarding", "lang": "en", "num": 3,
     "title": "New_Client_Onboarding_Savings",
     "text": "Banker: Good afternoon! How can I help you today? Client: Hi, I'd like to open a savings account. Banker: Absolutely! Our High-Yield Savings Account currently offers 4.5 percent APY. What's your name? Client: My name is Emily Rodriguez. Banker: Nice to meet you, Emily. Your account will be active immediately."},
    
    # Onboarding - Español
    {"category": "onboarding", "lang": "es", "num": 1,
     "title": "Onboarding_Nuevo_Cliente_Ahorros",
     "text": "Banquero: Buenos días, bienvenido a nuestro banco. Soy Carlos. Cliente: Hola, estoy interesado en abrir una cuenta de ahorros. Banquero: Excelente decisión. ¿Cuál es su nombre completo? Cliente: Mi nombre es Juan Pérez. Banquero: Mucho gusto, Juan. Su cuenta estará activa de inmediato."},
    
    {"category": "onboarding", "lang": "es", "num": 2,
     "title": "Onboarding_Nuevo_Cliente_Corriente",
     "text": "Banquero: Hola, ¿cómo puedo ayudarle? Cliente: Quiero abrir una cuenta corriente. Banquero: Perfecto, puedo ayudarle con eso. Mi nombre es María González. ¿Cuál es su nombre completo? Cliente: Soy Ana López Sánchez. Banquero: Mucho gusto, Ana. Su cuenta estará lista en unos minutos."},
    
    # Transfers - Inglés
    {"category": "transfers", "lang": "en", "num": 1,
     "title": "Client_Transfer_International",
     "text": "Agent: Thank you for calling First National Bank. This is Lisa speaking. How can I assist you today? Client: Hi, I need to make an international wire transfer. Agent: I can help you with that. How much would you like to transfer? Client: I need to transfer 5,000 British pounds. Agent: Perfect. Your transfer has been initiated."},
    
    {"category": "transfers", "lang": "en", "num": 2,
     "title": "Client_Transfer_Domestic",
     "text": "Agent: Good morning, First National Bank. This is Robert. How may I help you? Client: Hi, I need to transfer money to my daughter's account. Agent: I'd be happy to help you. How much would you like to transfer? Client: I want to send 2,500 dollars. Agent: Done! The transfer has been initiated."},
    
    # Transfers - Español
    {"category": "transfers", "lang": "es", "num": 1,
     "title": "Transferencia_Cliente_Nacional",
     "text": "Agente: Buenos días, Banco Nacional. Soy Patricia, ¿en qué puedo ayudarle? Cliente: Hola, necesito hacer una transferencia. Agente: Con gusto le ayudo. ¿Cuánto desea transferir? Cliente: Quiero transferir 1,200 dólares. Agente: Perfecto. La transferencia ha sido iniciada."},
    
    {"category": "transfers", "lang": "es", "num": 2,
     "title": "Transferencia_Cliente_Pago",
     "text": "Agente: Hola, gracias por llamar. Soy Miguel. Cliente: Necesito hacer un pago de una factura. Agente: Claro, puedo ayudarle con eso. ¿Cuál es el monto del pago? Cliente: Son 8,500 dólares. Agente: Muy bien. La transferencia se procesará en 1 a 2 días hábiles."},
    
    # Activity Report - Inglés
    {"category": "activity_report", "lang": "en", "num": 1,
     "title": "Banker_Activity_Investment_Consultation",
     "text": "Banker: Good afternoon, Mr. Thompson. Thank you for coming in today. I understand you'd like to discuss your investment portfolio? Client: Yes, I've been thinking about diversifying my investments. Banker: That's a very valid concern. Let me review your current portfolio. I'll prepare an activity report with our discussion points."},
    
    {"category": "activity_report", "lang": "en", "num": 2,
     "title": "Banker_Activity_Mortgage_Consultation",
     "text": "Banker: Hello, Mrs. Anderson. I understand you're interested in exploring mortgage options? Client: Yes, my husband and I are looking to buy our first home. Banker: Congratulations on finding a home! That's exciting. I can offer you a 30-year fixed-rate mortgage at 6.5 percent APR."},
    
    # Activity Report - Español
    {"category": "activity_report", "lang": "es", "num": 1,
     "title": "Reporte_Actividad_Credito",
     "text": "Banquero: Buenos días, Sr. García. Entiendo que está interesado en obtener un préstamo personal? Cliente: Sí, necesito un préstamo para renovar mi casa. Banquero: Perfecto. Basado en su perfil, puedo ofrecerle un préstamo personal de 25,000 dólares. Prepararé un reporte de actividad con todos los detalles."},
    
    {"category": "activity_report", "lang": "es", "num": 2,
     "title": "Reporte_Actividad_Planificacion",
     "text": "Banquero: Hola, Sra. Martínez. Entiendo que quiere revisar su planificación financiera para la jubilación? Cliente: Sí, tengo 45 años y quiero asegurarme de que estoy en el camino correcto. Banquero: Excelente que esté pensando en esto ahora. Prepararé un reporte detallado con todas nuestras recomendaciones."},
    
    # App Support - Inglés
    {"category": "app_support", "lang": "en", "num": 1,
     "title": "App_Support_Login_Issues",
     "text": "Support: Thank you for calling First National Bank technical support. This is Mark. How can I help you today? Client: Hi, I'm having trouble logging into the mobile app. Support: I understand how frustrating that can be. Let me help you resolve this. Let's try resetting your password."},
    
    {"category": "app_support", "lang": "en", "num": 2,
     "title": "App_Support_Transaction_Not_Showing",
     "text": "Support: Hello, this is First National Bank support. My name is Jennifer. How can I assist you? Client: Hi, I made a deposit this morning through the mobile app, but it's not showing up. Support: I'm sorry to hear that. Mobile check deposits typically take 1 to 2 business days to process."},
    
    # App Support - Español
    {"category": "app_support", "lang": "es", "num": 1,
     "title": "Soporte_App_Transferencia",
     "text": "Soporte: Buenos días, soporte técnico del Banco Nacional. Soy Laura. Cliente: Hola, intenté hacer una transferencia a través de la aplicación móvil, pero me da un error. Soporte: Entiendo, le ayudo a resolverlo. Primero, ¿puede verificar que tiene conexión a internet estable?"},
    
    {"category": "app_support", "lang": "es", "num": 2,
     "title": "Soporte_App_Notificaciones",
     "text": "Soporte: Hola, gracias por llamar. Soy Carlos del soporte técnico. Cliente: Hola, no estoy recibiendo notificaciones de la aplicación móvil. Soporte: Entiendo, eso puede ser molesto. Déjeme ayudarle a configurar las notificaciones. Vaya a Configuración en su teléfono."},
    
    # Regulatory - Inglés
    {"category": "regulatory", "lang": "en", "num": 1,
     "title": "Regulatory_Documentation_KYC",
     "text": "Banker: Good morning, this is First National Bank compliance department. I'm calling regarding your account. My name is Susan. Client: Good morning, Susan. What's this about? Banker: We're conducting a routine Know Your Customer review, and we need to update some information."},
    
    {"category": "regulatory", "lang": "en", "num": 2,
     "title": "Regulatory_Documentation_Tax",
     "text": "Banker: Hello, this is the tax documentation department. I'm calling regarding your account's tax reporting information. Client: Hi, what do you need? Banker: For tax reporting purposes, we need to verify your Social Security Number and ensure we have your correct mailing address."},
    
    # Regulatory - Español
    {"category": "regulatory", "lang": "es", "num": 1,
     "title": "Documentacion_Regulatoria_KYC",
     "text": "Banquero: Buenos días, departamento de cumplimiento del Banco Nacional. Llamo para actualizar información de su cuenta por requisitos regulatorios. Soy María. Cliente: Buenos días, ¿qué información necesitan? Banquero: Estamos realizando una revisión rutinaria de Conozca a Su Cliente."},
    
    {"category": "regulatory", "lang": "es", "num": 2,
     "title": "Documentacion_Regulatoria_Fiscal",
     "text": "Banquero: Hola, departamento de documentación fiscal. Llamo para verificar la información fiscal de su cuenta. Cliente: Hola, ¿qué necesitan? Banquero: Para reportes fiscales, necesitamos verificar su número de identificación fiscal y asegurarnos de que tenemos su dirección correcta."},
]

print(f"Total de conversaciones a generar: {len(conversations)}\n")
print("=" * 60)
print("Generando archivos de audio...")
print("=" * 60)

file_count = 0
errors = []

for i, conv in enumerate(conversations, 1):
    filename = f"{conv['category']}_{conv['lang']}_{conv['num']:02d}_{conv['title']}.mp4"
    filepath = output_dir / filename
    
    print(f"\n[{i}/{len(conversations)}] {filename}")
    
    # Verificar si ya existe
    if filepath.exists():
        print(f"  ⚠ Ya existe, omitiendo...")
        file_count += 1
        continue
    
    try:
        # Generar MP3 primero
        mp3_path = filepath.with_suffix('.mp3')
        print(f"  - Generando audio con TTS ({conv['lang']})...")
        
        tts = gTTS(text=conv['text'], lang='en' if conv['lang'] == 'en' else 'es', slow=False)
        tts.save(str(mp3_path))
        
        if not mp3_path.exists():
            raise Exception("No se pudo crear el archivo MP3")
        
        print(f"  - MP3 creado ({mp3_path.stat().st_size / 1024:.1f} KB)")
        
        # Renombrar a MP4 (compatible con la mayoría de reproductores)
        mp3_path.rename(filepath)
        
        if filepath.exists():
            size_kb = filepath.stat().st_size / 1024
            file_count += 1
            print(f"  ✓ Creado: {filename} ({size_kb:.1f} KB)")
        else:
            raise Exception("No se pudo renombrar a MP4")
            
    except Exception as e:
        error_msg = f"Error en {filename}: {str(e)}"
        print(f"  ✗ {error_msg}")
        errors.append(error_msg)
        continue

print("\n" + "=" * 60)
print(f"Resumen:")
print(f"  ✓ Archivos generados: {file_count}")
print(f"  ✗ Errores: {len(errors)}")
print("=" * 60)

if file_count > 0:
    print("\nArchivos creados:")
    for f in sorted(output_dir.glob("*.mp4")):
        size_kb = f.stat().st_size / 1024
        print(f"  - {f.name} ({size_kb:.1f} KB)")

if errors:
    print("\nErrores encontrados:")
    for error in errors:
        print(f"  - {error}")

print(f"\n✓ Proceso completado. Archivos en: {output_dir.absolute()}")

