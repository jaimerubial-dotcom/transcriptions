"""
Script para generar archivos MP4 de audio de conversaciones bancarias
Genera archivos MP4 válidos con moov atom en la posición correcta
"""

import os
import sys
import subprocess
from pathlib import Path
from typing import List, Dict
import argparse

# Agregar el directorio raíz al path
root_dir = Path(__file__).parent
if str(root_dir) not in sys.path:
    sys.path.insert(0, str(root_dir))


# Definición de conversaciones bancarias
CONVERSATIONS = [
    # Onboarding
    {
        'category': 'onboarding',
        'language': 'en',
        'number': '01',
        'title': 'New_Client_Onboarding_Investment',
        'text': 'Welcome to our bank. Today we will help you set up your investment account. First, we need to verify your identity and collect some basic information.'
    },
    {
        'category': 'onboarding',
        'language': 'en',
        'number': '02',
        'title': 'New_Client_Onboarding_Business',
        'text': 'Thank you for choosing our bank for your business needs. We will guide you through the process of opening a business account. Please have your business documents ready.'
    },
    {
        'category': 'onboarding',
        'language': 'en',
        'number': '03',
        'title': 'New_Client_Onboarding_Savings',
        'text': 'We are pleased to help you open a savings account. This account offers competitive interest rates and flexible terms. Let me explain the different options available.'
    },
    {
        'category': 'onboarding',
        'language': 'es',
        'number': '01',
        'title': 'Onboarding_Nuevo_Cliente_Ahorros',
        'text': 'Bienvenido a nuestro banco. Hoy le ayudaremos a abrir una cuenta de ahorros. Esta cuenta ofrece tasas de interés competitivas y términos flexibles. Permítame explicarle las diferentes opciones disponibles.'
    },
    {
        'category': 'onboarding',
        'language': 'es',
        'number': '02',
        'title': 'Onboarding_Nuevo_Cliente_Corriente',
        'text': 'Gracias por elegir nuestro banco para sus necesidades comerciales. Le guiaremos a través del proceso de apertura de una cuenta corriente. Por favor, tenga sus documentos comerciales listos.'
    },
    # Transfers
    {
        'category': 'transfers',
        'language': 'en',
        'number': '01',
        'title': 'Client_Transfer_International',
        'text': 'I would like to make an international transfer to my account in Europe. What are the fees and processing time for this transaction?'
    },
    {
        'category': 'transfers',
        'language': 'en',
        'number': '02',
        'title': 'Client_Transfer_Domestic',
        'text': 'I need to transfer funds to another account in the same bank. Can you help me process this domestic transfer?'
    },
    {
        'category': 'transfers',
        'language': 'es',
        'number': '01',
        'title': 'Transferencia_Cliente_Nacional',
        'text': 'Necesito transferir fondos a otra cuenta en el mismo banco. ¿Puede ayudarme a procesar esta transferencia nacional?'
    },
    {
        'category': 'transfers',
        'language': 'es',
        'number': '02',
        'title': 'Transferencia_Cliente_Pago',
        'text': 'Quiero realizar un pago de factura a través de la aplicación móvil. ¿Cuál es el proceso y cuánto tiempo tarda en procesarse?'
    },
    # Activity Reports
    {
        'category': 'activity_report',
        'language': 'en',
        'number': '01',
        'title': 'Banker_Activity_Investment_Consultation',
        'text': 'Good morning. I am calling to discuss your investment portfolio. Based on our recent analysis, I would like to recommend some adjustments to optimize your returns.'
    },
    {
        'category': 'activity_report',
        'language': 'en',
        'number': '02',
        'title': 'Banker_Activity_Mortgage_Consultation',
        'text': 'Hello, I am following up on your mortgage application. We have reviewed your documents and would like to schedule a meeting to discuss the next steps.'
    },
    {
        'category': 'activity_report',
        'language': 'es',
        'number': '01',
        'title': 'Reporte_Actividad_Credito',
        'text': 'Buenos días. Le llamo para discutir su solicitud de crédito. Hemos revisado su documentación y nos gustaría programar una reunión para discutir los próximos pasos.'
    },
    {
        'category': 'activity_report',
        'language': 'es',
        'number': '02',
        'title': 'Reporte_Actividad_Planificacion',
        'text': 'Hola, estoy siguiendo su solicitud de planificación financiera. Basado en nuestro análisis reciente, me gustaría recomendar algunos ajustes para optimizar sus retornos.'
    },
    # App Support
    {
        'category': 'app_support',
        'language': 'en',
        'number': '01',
        'title': 'App_Support_Login_Issues',
        'text': 'I am having trouble logging into the mobile banking app. I have tried resetting my password but still cannot access my account. Can you help me?'
    },
    {
        'category': 'app_support',
        'language': 'en',
        'number': '02',
        'title': 'App_Support_Transaction_Not_Showing',
        'text': 'I made a transaction yesterday but it is not showing in my transaction history. The money was deducted from my account. Can you check what happened?'
    },
    {
        'category': 'app_support',
        'language': 'es',
        'number': '01',
        'title': 'Soporte_App_Transferencia',
        'text': 'Estoy teniendo problemas para realizar una transferencia a través de la aplicación móvil. El proceso se queda cargando y no se completa. ¿Puede ayudarme?'
    },
    {
        'category': 'app_support',
        'language': 'es',
        'number': '02',
        'title': 'Soporte_App_Notificaciones',
        'text': 'No estoy recibiendo notificaciones de la aplicación bancaria. He verificado la configuración pero las notificaciones siguen sin llegar. ¿Qué puedo hacer?'
    },
    # Regulatory
    {
        'category': 'regulatory',
        'language': 'en',
        'number': '01',
        'title': 'Regulatory_Documentation_KYC',
        'text': 'We need to update your Know Your Customer documentation. This is a regulatory requirement that must be completed annually. Please provide the following documents.'
    },
    {
        'category': 'regulatory',
        'language': 'en',
        'number': '02',
        'title': 'Regulatory_Documentation_Tax',
        'text': 'As part of our compliance procedures, we need to collect your tax identification number and verify your tax status. This information is required by law.'
    },
    {
        'category': 'regulatory',
        'language': 'es',
        'number': '01',
        'title': 'Documentacion_Regulatoria_KYC',
        'text': 'Necesitamos actualizar su documentación de Conozca a su Cliente. Este es un requisito regulatorio que debe completarse anualmente. Por favor, proporcione los siguientes documentos.'
    },
    {
        'category': 'regulatory',
        'language': 'es',
        'number': '02',
        'title': 'Documentacion_Regulatoria_Fiscal',
        'text': 'Como parte de nuestros procedimientos de cumplimiento, necesitamos recopilar su número de identificación fiscal y verificar su estado fiscal. Esta información es requerida por ley.'
    },
]


def check_dependencies() -> Dict[str, bool]:
    """Verifica que las dependencias necesarias estén instaladas"""
    deps = {
        'ffmpeg': False,
        'gtts': False
    }
    
    # Verificar ffmpeg
    try:
        result = subprocess.run(
            ['ffmpeg', '-version'],
            capture_output=True,
            text=True,
            timeout=5
        )
        if result.returncode == 0:
            deps['ffmpeg'] = True
    except (subprocess.CalledProcessError, FileNotFoundError, subprocess.TimeoutExpired):
        pass
    
    # Verificar gtts
    try:
        import gtts
        deps['gtts'] = True
    except ImportError:
        pass
    
    return deps


def generate_audio_with_gtts(text: str, language: str, output_file: Path) -> bool:
    """
    Genera audio usando Google Text-to-Speech (gTTS)
    
    Args:
        text: Texto a convertir a audio
        language: Código de idioma ('en' o 'es')
        output_file: Archivo de salida (MP3)
        
    Returns:
        True si se generó correctamente
    """
    try:
        from gtts import gTTS
        
        # Crear objeto gTTS
        tts = gTTS(text=text, lang=language, slow=False)
        
        # Guardar como MP3 temporal
        temp_mp3 = output_file.with_suffix('.mp3')
        tts.save(str(temp_mp3))
        
        return temp_mp3.exists()
    except Exception as e:
        print(f"  [ERROR] Error generando audio con gTTS: {e}")
        return False


def convert_to_valid_mp4(input_mp3: Path, output_mp4: Path) -> bool:
    """
    Convierte MP3 a MP4 válido con moov atom en la posición correcta
    
    Args:
        input_mp3: Archivo MP3 de entrada
        output_mp4: Archivo MP4 de salida
        
    Returns:
        True si se convirtió correctamente
    """
    try:
        # Comando ffmpeg para crear MP4 válido con moov atom al principio
        command = [
            'ffmpeg',
            '-i', str(input_mp3),
            '-c:a', 'aac',  # Codec de audio AAC
            '-b:a', '128k',  # Bitrate
            '-movflags', '+faststart',  # Mover moov atom al principio
            '-y',  # Sobrescribir si existe
            str(output_mp4)
        ]
        
        result = subprocess.run(
            command,
            check=True,
            capture_output=True,
            text=True,
            timeout=300
        )
        
        # Verificar que el archivo se creó y tiene contenido
        if output_mp4.exists() and output_mp4.stat().st_size > 0:
            return True
        else:
            print(f"  [ERROR] Archivo MP4 creado pero está vacío")
            return False
            
    except subprocess.CalledProcessError as e:
        error_msg = e.stderr if e.stderr else str(e)
        print(f"  [ERROR] Error convirtiendo a MP4: {error_msg[:200]}")
        return False
    except subprocess.TimeoutExpired:
        print(f"  [ERROR] Timeout al convertir a MP4")
        return False
    except Exception as e:
        print(f"  [ERROR] Error inesperado: {e}")
        return False


def generate_mp4_file(conversation: Dict, output_dir: Path, force: bool = False) -> bool:
    """
    Genera un archivo MP4 para una conversación
    
    Args:
        conversation: Diccionario con información de la conversación
        output_dir: Directorio de salida
        force: Si True, sobrescribe archivos existentes
        
    Returns:
        True si se generó correctamente
    """
    # Construir nombre de archivo
    filename = f"{conversation['category']}_{conversation['language']}_{conversation['number']}_{conversation['title']}.mp4"
    output_file = output_dir / filename
    
    # Si el archivo ya existe y no se fuerza, saltar
    if output_file.exists() and not force:
        print(f"  [SKIP] {filename} ya existe (usa --force para regenerar)")
        return True
    
    print(f"  Generando: {filename}...")
    
    # Generar MP3 con gTTS
    temp_mp3 = output_file.with_suffix('.mp3')
    if not generate_audio_with_gtts(conversation['text'], conversation['language'], temp_mp3):
        return False
    
    # Convertir MP3 a MP4 válido
    if not convert_to_valid_mp4(temp_mp3, output_file):
        # Limpiar MP3 temporal
        if temp_mp3.exists():
            try:
                temp_mp3.unlink()
            except:
                pass
        return False
    
    # Limpiar MP3 temporal
    if temp_mp3.exists():
        try:
            temp_mp3.unlink()
        except:
            pass
    
    print(f"  [OK] {filename} generado correctamente")
    return True


def main():
    """Función principal"""
    parser = argparse.ArgumentParser(
        description='Genera archivos MP4 de audio de conversaciones bancarias'
    )
    parser.add_argument(
        '--output-dir',
        type=str,
        default=None,
        help='Directorio de salida (default: mock_data/audios)'
    )
    parser.add_argument(
        '--force',
        action='store_true',
        help='Regenerar archivos existentes'
    )
    parser.add_argument(
        '--category',
        type=str,
        default=None,
        help='Generar solo una categoría (onboarding, transfers, etc.)'
    )
    parser.add_argument(
        '--language',
        type=str,
        default=None,
        choices=['en', 'es'],
        help='Generar solo un idioma'
    )
    
    args = parser.parse_args()
    
    # Determinar directorio de salida
    if args.output_dir:
        output_dir = Path(args.output_dir)
    else:
        output_dir = root_dir / 'mock_data' / 'audios'
    
    output_dir.mkdir(parents=True, exist_ok=True)
    
    print("=" * 70)
    print("GENERADOR DE AUDIOS BANCARIOS")
    print("=" * 70)
    print()
    print(f"Directorio de salida: {output_dir}")
    print()
    
    # Verificar dependencias
    print("Verificando dependencias...")
    deps = check_dependencies()
    
    if not deps['ffmpeg']:
        print("[ERROR] ffmpeg no está instalado o no está en el PATH")
        print("  Instala ffmpeg desde: https://ffmpeg.org/download.html")
        return 1
    
    if not deps['gtts']:
        print("[ERROR] gtts no está instalado")
        print("  Instala con: pip install gtts")
        return 1
    
    print("  ✓ ffmpeg encontrado")
    print("  ✓ gtts encontrado")
    print()
    
    # Filtrar conversaciones según argumentos
    conversations = CONVERSATIONS
    if args.category:
        conversations = [c for c in conversations if c['category'] == args.category]
    if args.language:
        conversations = [c for c in conversations if c['language'] == args.language]
    
    if not conversations:
        print("[ERROR] No se encontraron conversaciones con los filtros especificados")
        return 1
    
    print(f"Generando {len(conversations)} archivo(s) MP4...")
    print()
    
    # Generar archivos
    success_count = 0
    failed_count = 0
    
    for conversation in conversations:
        if generate_mp4_file(conversation, output_dir, force=args.force):
            success_count += 1
        else:
            failed_count += 1
    
    # Resumen
    print()
    print("=" * 70)
    print("RESUMEN")
    print("=" * 70)
    print(f"Total: {len(conversations)}")
    print(f"Exitosos: {success_count}")
    print(f"Fallidos: {failed_count}")
    print()
    
    if failed_count > 0:
        print("[WARNING] Algunos archivos no se pudieron generar")
        return 1
    else:
        print("[OK] Todos los archivos se generaron correctamente")
        return 0


if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\n\n[INFO] Cancelado por el usuario")
        sys.exit(1)
    except Exception as e:
        print(f"\n[ERROR] {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)





