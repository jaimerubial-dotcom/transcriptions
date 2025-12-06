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
    
    Args:
        input_file_path: Ruta al archivo MP4 a arreglar
        
    Returns:
        Ruta al archivo arreglado (puede ser el mismo si ya estaba bien)
    """
    input_path = Path(input_file_path)
    
    # Solo procesar archivos MP4
    if input_path.suffix.lower() != '.mp4':
        return input_file_path
    
    # Crear archivo temporal para el arreglo
    temp_file = input_path.parent / f"{input_path.stem}_fixed{input_path.suffix}"
    
    # Comando para mover moov atom al principio usando faststart
    command = [
        "ffmpeg",
        "-i", str(input_path),
        "-c", "copy",  # Copiar sin re-encodear (rápido)
        "-movflags", "+faststart",  # Mover moov atom al principio
        "-y",  # Sobrescribir si existe
        str(temp_file)
    ]
    
    try:
        # Ejecutar ffmpeg para arreglar el archivo
        result = subprocess.run(
            command,
            check=True,
            capture_output=True,
            text=True
        )
        
        # Si se creó correctamente, reemplazar el original
        if temp_file.exists() and temp_file.stat().st_size > 0:
            # Eliminar el archivo original
            try:
                input_path.unlink()
            except Exception as e:
                print(f"  [WARNING] No se pudo eliminar original: {e}")
                # Si no se puede eliminar, usar el temporal
                return str(temp_file)
            
            # Renombrar el temporal al nombre original
            try:
                temp_file.rename(input_path)
                print(f"  [OK] Archivo MP4 arreglado: {input_path.name}")
                return str(input_path)
            except Exception as e:
                print(f"  [WARNING] No se pudo renombrar: {e}")
                # Si no se puede renombrar, devolver el temporal
                return str(temp_file)
        else:
            print(f"  [WARNING] No se pudo arreglar el archivo, usando original")
            if temp_file.exists():
                temp_file.unlink()
            return input_file_path
            
    except subprocess.CalledProcessError as e:
        error_msg = e.stderr if hasattr(e, 'stderr') and e.stderr else str(e)
        print(f"  [WARNING] Error al arreglar MP4: {error_msg[:200]}")
        print(f"  [INFO] Intentando procesar el archivo original...")
        # Limpiar archivo temporal si existe
        if temp_file.exists():
            try:
                temp_file.unlink()
            except:
                pass
        return input_file_path
    except Exception as e:
        print(f"  [WARNING] Error inesperado al arreglar MP4: {e}")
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
            "-fflags", "+genpts"  # Generar PTS si faltan
        ])
    else:
        print(f"Unsupported MIME main type: {main_type}")
        return ""
    
    command.extend([output_file_path, "-y"])

    try:
        subprocess.run(command, check=True, capture_output=True, text=True)
        return output_file_path
    except subprocess.CalledProcessError as e:
        error_msg = e.stderr if hasattr(e, 'stderr') and e.stderr else str(e)
        print(f"Error while converting using ffmpeg: {error_msg}")
        
        # Si el error es sobre moov atom y no se arregló antes, intentar arreglarlo ahora
        if "moov atom not found" in error_msg.lower() and fix_mp4 and main_type == 'video':
            print("  Intentando arreglar MP4 y reintentar...")
            fixed_path = fix_mp4_moov_atom(input_file_path)
            if fixed_path != input_file_path:
                # Reintentar conversión con archivo arreglado
                command[2] = fixed_path  # Reemplazar input_file_path con fixed_path
                try:
                    subprocess.run(command, check=True, capture_output=True, text=True)
                    return output_file_path
                except subprocess.CalledProcessError as e2:
                    print(f"Error después de arreglar MP4: {e2.stderr if hasattr(e2, 'stderr') and e2.stderr else str(e2)}")
        
        return ""
