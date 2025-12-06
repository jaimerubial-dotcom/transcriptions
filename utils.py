import os
import subprocess
from mimetypes import guess_type
from pathlib import Path

from global_variables import BASE_DATA_CONVERTED_RECORDINGS_DIRECTORY


def fix_mp4_moov_atom(input_file_path: str) -> str:
    """
    Arregla archivos MP4 moviendo el moov atom al principio del archivo.
    Esto soluciona el error "moov atom not found" que ocurre cuando
    el moov atom está al final del archivo.
    
    Si el archivo está corrupto, intenta re-encodearlo completamente.
    
    Args:
        input_file_path: Ruta al archivo MP4 a arreglar
        
    Returns:
        Ruta al archivo arreglado (puede ser el mismo si ya estaba bien)
    """
    input_path = Path(input_file_path)
    
    # Solo procesar archivos MP4
    if input_path.suffix.lower() != '.mp4':
        return input_file_path
    
    if not input_path.exists():
        print(f"  [ERROR] Archivo no existe: {input_path}")
        return input_file_path
    
    # Crear archivo temporal para el arreglo
    temp_file = input_path.parent / f"{input_path.stem}_fixed{input_path.suffix}"
    
    # Método 1: Intentar mover moov atom sin re-encodear (rápido)
    command_fast = [
        "ffmpeg",
        "-i", str(input_path),
        "-c", "copy",  # Copiar sin re-encodear (rápido)
        "-movflags", "+faststart",  # Mover moov atom al principio
        "-y",  # Sobrescribir si existe
        str(temp_file)
    ]
    
    try:
        # Intentar método rápido primero
        result = subprocess.run(
            command_fast,
            check=True,
            capture_output=True,
            text=True,
            timeout=300  # 5 minutos máximo
        )
        
        # Si se creó correctamente, verificar que tiene contenido
        if temp_file.exists() and temp_file.stat().st_size > 0:
            # Reemplazar el original
            try:
                input_path.unlink()
                temp_file.rename(input_path)
                print(f"  [OK] Archivo MP4 arreglado (método rápido): {input_path.name}")
                return str(input_path)
            except Exception as e:
                print(f"  [WARNING] No se pudo reemplazar: {e}")
                return str(temp_file)
        else:
            raise ValueError("Archivo temporal vacío o no creado")
            
    except (subprocess.CalledProcessError, ValueError) as e:
        # Si falla el método rápido, el archivo puede estar corrupto
        # Intentar re-encodear completamente
        print(f"  [INFO] Método rápido falló, intentando re-encodear completamente...")
        
        if temp_file.exists():
            try:
                temp_file.unlink()
            except:
                pass
        
        # Método 2: Re-encodear completamente (más lento pero más robusto)
        command_reencode = [
            "ffmpeg",
            "-i", str(input_path),
            "-c:v", "libx264",  # Re-encodear video
            "-preset", "fast",  # Preset rápido
            "-crf", "23",  # Calidad
            "-c:a", "aac",  # Re-encodear audio
            "-b:a", "128k",  # Bitrate audio
            "-movflags", "+faststart",  # Mover moov atom al principio
            "-y",  # Sobrescribir si existe
            str(temp_file)
        ]
        
        try:
            result = subprocess.run(
                command_reencode,
                check=True,
                capture_output=True,
                text=True,
                timeout=600  # 10 minutos máximo para re-encodear
            )
            
            if temp_file.exists() and temp_file.stat().st_size > 0:
                # Reemplazar el original
                try:
                    input_path.unlink()
                    temp_file.rename(input_path)
                    print(f"  [OK] Archivo MP4 re-encodado y arreglado: {input_path.name}")
                    return str(input_path)
                except Exception as e:
                    print(f"  [WARNING] No se pudo reemplazar: {e}")
                    return str(temp_file)
            else:
                raise ValueError("Archivo temporal vacío después de re-encodear")
                
        except subprocess.CalledProcessError as e2:
            error_msg = e2.stderr if hasattr(e2, 'stderr') and e2.stderr else str(e2)
            print(f"  [ERROR] No se pudo re-encodear MP4: {error_msg[:300]}")
            if temp_file.exists():
                try:
                    temp_file.unlink()
                except:
                    pass
            return input_file_path
        except Exception as e2:
            print(f"  [ERROR] Error inesperado al re-encodear: {e2}")
            if temp_file.exists():
                try:
                    temp_file.unlink()
                except:
                    pass
            return input_file_path
            
    except Exception as e:
        error_msg = str(e)
        print(f"  [ERROR] Error inesperado al arreglar MP4: {error_msg[:200]}")
        if temp_file.exists():
            try:
                temp_file.unlink()
            except:
                pass
        return input_file_path


def convert_to_wav(input_file_path, fix_mp4=True):
    """
    Convierte un archivo de audio/video a WAV.
    
    Args:
        input_file_path: Ruta al archivo de entrada
        fix_mp4: Si True, intenta arreglar archivos MP4 con moov atom al final
        
    Returns:
        Ruta al archivo WAV convertido, o "" si hubo error
    """
    mime_type, encoding = guess_type(input_file_path)

    if mime_type is None:
        print(f"Could not determine the MIME type of the file: {input_file_path}")
        return ""
    
    main_type = mime_type.split('/')[0]
    file_path = input_file_path
    
    # Arreglar MP4 si es necesario (moov atom al final)
    if fix_mp4 and main_type == 'video' and Path(input_file_path).suffix.lower() == '.mp4':
        print(f"  Verificando/arreglando MP4: {Path(input_file_path).name}...")
        file_path = fix_mp4_moov_atom(input_file_path)

    filename = ".".join(os.path.basename(file_path).split(".")[:-1])
    output_file_path = os.path.join(BASE_DATA_CONVERTED_RECORDINGS_DIRECTORY, filename + ".wav")

    command = ["ffmpeg", "-i", file_path]

    if main_type == 'audio':
        command.extend(["-ac", "1", "-ar", "16000", "-acodec", "pcm_s16le"])
    elif main_type == 'video':
        # Agregar opciones para manejar mejor archivos MP4 problemáticos
        command.extend([
            "-vn",  # No video
            "-ac", "1",  # Mono
            "-ar", "16000",  # Sample rate
            "-acodec", "pcm_s16le",  # Codec
            "-ignore_unknown",  # Ignorar streams desconocidos
            "-fflags", "+genpts+discardcorrupt",  # Generar PTS y descartar datos corruptos
            "-err_detect", "ignore_err",  # Ignorar errores de detección
            "-analyzeduration", "2147483647",  # Analizar todo el archivo
            "-probesize", "2147483647"  # Probar todo el archivo
        ])
    else:
        print(f"Unsupported MIME main type: {main_type}")
        return ""
    
    command.extend([output_file_path, "-y"])

    try:
        subprocess.run(command, check=True, capture_output=True, text=True, timeout=600)
        return output_file_path
    except subprocess.CalledProcessError as e:
        error_msg = e.stderr if hasattr(e, 'stderr') and e.stderr else str(e)
        print(f"Error while converting using ffmpeg: {error_msg[:500]}")
        
        # Si el error es sobre moov atom o datos inválidos, intentar arreglarlo
        if ("moov atom not found" in error_msg.lower() or 
            "invalid data" in error_msg.lower() or
            "invalid" in error_msg.lower()) and fix_mp4 and main_type == 'video':
            print("  Archivo parece corrupto, intentando arreglar MP4 y reintentar...")
            fixed_path = fix_mp4_moov_atom(input_file_path)
            if fixed_path != input_file_path:
                # Reintentar conversión con archivo arreglado
                command[2] = fixed_path  # Reemplazar input_file_path con fixed_path
                try:
                    subprocess.run(command, check=True, capture_output=True, text=True, timeout=600)
                    return output_file_path
                except subprocess.CalledProcessError as e2:
                    error_msg2 = e2.stderr if hasattr(e2, 'stderr') and e2.stderr else str(e2)
                    print(f"Error después de arreglar MP4: {error_msg2[:500]}")
                    # Si aún falla, el archivo puede estar muy corrupto
                    print("  [ERROR] El archivo MP4 parece estar muy corrupto y no se puede procesar")
        
        return ""
    except subprocess.TimeoutExpired:
        print(f"Timeout al convertir {input_file_path} (más de 10 minutos)")
        return ""
