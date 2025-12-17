# IMPORTANTE: Configurar Celery ANTES de importar current_app
# Esto asegura que la configuración se establezca antes de que Celery use valores por defecto
import os
import sys

# Cargar .env ANTES de importar config para que las variables estén disponibles
try:
    from dotenv import load_dotenv
    from pathlib import Path
    root_dir = Path(__file__).parent
    env_path = root_dir / ".env"
    if env_path.exists():
        load_dotenv(env_path)
        print(f"[TASKS] Loaded .env from: {env_path}")
        # Debug: mostrar USE_VLLM si está definido
        if 'USE_VLLM' in os.environ:
            print(f"[TASKS] USE_VLLM from .env: {os.getenv('USE_VLLM')}")
    else:
        env_path = Path.cwd() / ".env"
        if env_path.exists():
            load_dotenv(env_path)
            print(f"[TASKS] Loaded .env from: {env_path}")
            if 'USE_VLLM' in os.environ:
                print(f"[TASKS] USE_VLLM from .env: {os.getenv('USE_VLLM')}")
        else:
            print(f"[TASKS] No .env file found")
except ImportError:
    print("[TASKS] python-dotenv not available, .env file will not be loaded")

from config import get_config

# Limpiar variables de entorno que puedan sobrescribir la configuración
env_vars_to_remove = ['CELERY_BROKER_URL', 'BROKER_URL', 'CELERY_BROKER']
for env_var in env_vars_to_remove:
    if env_var in os.environ:
        del os.environ[env_var]

# Obtener configuración y construir URL del broker
config = get_config()
broker_url = config.rabbitmq_broker_url

# Verificar que la URL tiene el usuario correcto
if '@' in broker_url:
    url_username = broker_url.split('://')[1].split(':')[0]
    if url_username != config.rabbitmq_username:
        import warnings
        warnings.warn(f"Usuario en URL ({url_username}) no coincide con configurado ({config.rabbitmq_username})")

# Establecer variable de entorno para que Celery la use
# Esto es necesario porque cuando se inicia como worker, Celery lee de las variables de entorno
# IMPORTANTE: Establecer ANTES de importar Celery para que lo use desde el inicio
os.environ['CELERY_BROKER_URL'] = broker_url
os.environ['BROKER_URL'] = broker_url  # Algunas versiones de Celery usan BROKER_URL

from celery import Celery, current_app as celery
from speech import get_speech_transcription
from diarization import perform_diarization, align_transcription_with_diarization, get_diarization_summary
from classify_transcription import classify_transcription, get_classification_summary
from summary import get_minutes_of_meeting
from recommendations import get_next_steps_recommendations, get_priority_recommendations

# Importar funciones vLLM si están disponibles
# IMPORTANTE: Intentar importar en el nivel del módulo para que esté disponible en todos los workers
VLLM_AVAILABLE = False
get_minutes_of_meeting_vllm = None
get_next_steps_recommendations_vllm = None
get_priority_recommendations_vllm = None

try:
    print("[TASKS] Attempting to import vLLM modules...")
    from summary_vllm import get_minutes_of_meeting_vllm
    print("[TASKS] ✓ summary_vllm imported successfully")
    from recommendations_vllm import get_next_steps_recommendations_vllm, get_priority_recommendations_vllm
    print("[TASKS] ✓ recommendations_vllm imported successfully")
    VLLM_AVAILABLE = True
    print("[TASKS] ✓ All vLLM modules imported successfully")
except ImportError as e:
    VLLM_AVAILABLE = False
    get_minutes_of_meeting_vllm = None
    get_next_steps_recommendations_vllm = None
    get_priority_recommendations_vllm = None
    print(f"[TASKS] ✗ ImportError importing vLLM modules: {e}")
    print(f"[TASKS] Make sure summary_vllm.py and recommendations_vllm.py exist in the meetings directory")
    import traceback
    traceback.print_exc()
except Exception as e:
    VLLM_AVAILABLE = False
    get_minutes_of_meeting_vllm = None
    get_next_steps_recommendations_vllm = None
    get_priority_recommendations_vllm = None
    print(f"[TASKS] ✗ ERROR importing vLLM modules: {e}")
    import traceback
    traceback.print_exc()
from workflow_utils import (
    ProcessingMetrics, validate_audio_file, validate_transcription,
    validate_diarization, validate_classification_result, retry_on_failure,
    save_checkpoint, load_checkpoint, clear_memory_cache
)
from quality_improvements import (
    improve_transcription_quality, validate_and_improve_diarization,
    validate_summary_quality, validate_recommendations_quality,
    improve_entity_extraction_quality, validate_classification_quality
)

# Importar FinBERT si está disponible (para uso en tasks.py)
try:
    from classify_finbert import get_classification_summary as finbert_get_summary
    FINBERT_AVAILABLE = True
except ImportError:
    FINBERT_AVAILABLE = False
    finbert_get_summary = None
import time
from pathlib import Path
from datetime import datetime

# Intentar obtener la instancia de Celery actual
# Si no existe (cuando se usa desde process_mock_audios.py), crear una nueva
try:
    # Verificar si current_app está configurado
    _ = celery.main
    # Si existe, verificar que use la URL correcta
    current_broker = celery.conf.broker_url or celery.conf.broker
    if current_broker != broker_url:
        # Forzar actualización de la configuración
        celery.conf.broker_url = broker_url
        celery.conf.broker = broker_url
        celery.set_default()
    celery_app = celery
except (AttributeError, RuntimeError):
    # Si no hay instancia actual, crear una nueva
    # La configuracion ya se obtuvo arriba
    
    # Log para debugging (sin mostrar contraseña)
    broker_url_display = broker_url
    if '@' in broker_url:
        parts = broker_url.split('@')
        auth_part = parts[0]
        if ':' in auth_part:
            username = auth_part.split('://')[1].split(':')[0]
            broker_url_display = broker_url.replace(f":{config.rabbitmq_password}", ":****")
    print(f"[DEBUG] Configurando Celery con broker: {broker_url_display}")
    
    # Verificar que la URL tiene credenciales
    if 'guest' in broker_url.lower() or '@' not in broker_url:
        print(f"[ERROR] La URL del broker parece incorrecta o usa guest: {broker_url_display}")
        print(f"[ERROR] Usuario esperado: {config.rabbitmq_username}")
    
    # Crear instancia de Celery CON el broker en el constructor
    # Esto es más directo y evita que Celery use valores por defecto
    celery_app = Celery(
        'meetings',
        broker=broker_url,  # Establecer directamente en el constructor
        backend=config.redis_backend_url
    )
    
    # Configurar broker y backend explícitamente también en la configuración
    celery_app.conf.broker_url = broker_url
    celery_app.conf.broker = broker_url
    celery_app.conf.result_backend = config.redis_backend_url
    
    # Actualizar configuración completa
    celery_app.conf.update(
        broker_url=broker_url,
        broker=broker_url,
        result_backend=config.redis_backend_url,
        broker_connection_retry_on_startup=True,
        broker_connection_retry=True,
        broker_connection_max_retries=10
    )
    
    # Forzar que use la URL configurada (no valores por defecto)
    # IMPORTANTE: Usar set_default() y set_current() para establecer correctamente
    # la aplicación actual para que 'from celery import current_app' funcione
    celery_app.set_default()
    celery_app.set_current()  # Establecer como aplicación actual en el thread-local
    
    # Verificar que se estableció correctamente
    actual_broker = celery_app.conf.broker_url or celery_app.conf.broker
    if actual_broker != broker_url:
        print(f"[WARNING] Broker URL no coincide!")
        print(f"  Configurado: {broker_url_display}")
        print(f"  Actual broker_url: {celery_app.conf.broker_url}")
        print(f"  Actual broker: {celery_app.conf.broker}")
    else:
        print(f"[DEBUG] Broker URL confirmado: {broker_url_display}")
    
    # Verificar que el usuario en la URL es correcto
    if '@' in actual_broker:
        url_username = actual_broker.split('://')[1].split(':')[0]
        if url_username != config.rabbitmq_username:
            print(f"[WARNING] Usuario en URL ({url_username}) no coincide con configurado ({config.rabbitmq_username})")
        else:
            print(f"[DEBUG] Usuario confirmado en URL: {url_username}")
    
    # IMPORTANTE: Forzar que la instancia use la URL correcta al crear conexiones
    # Esto asegura que cuando se llama a .delay(), use la URL correcta
    # Sobrescribir el metodo que obtiene la URL del broker si existe
    try:
        # Forzar que el broker_connection use la URL correcta
        celery_app.conf.broker_connection_retry = True
        celery_app.conf.broker_connection_retry_on_startup = True
    except:
        pass

@celery_app.task(bind=True)
def process_audio(self, audio_path, filename):
    # IMPORTANTE: Declarar variables globales al inicio de la función
    # para evitar errores de "used prior to global declaration"
    global VLLM_AVAILABLE, get_minutes_of_meeting_vllm, get_next_steps_recommendations_vllm, get_priority_recommendations_vllm
    
    print("[TASKS] Starting audio processing...")
    self.update_state(state='STARTED', meta={'info': 'Processing Audio File.', 'audio_path': audio_path, 'audio_filename': filename})
    
    # Inicializar métricas
    metrics = ProcessingMetrics()
    metrics.start_step('total')
    
    # MEJORA 1: Validar archivo de audio al inicio
    print("[TASKS] Validating audio file...")
    is_valid, validation_result = validate_audio_file(audio_path)
    if not is_valid:
        error_msg = f"Audio file validation failed: {validation_result.get('errors', [])}"
        print(f"[TASKS] ERROR: {error_msg}")
        self.update_state(state='FAILURE', meta={'error': error_msg, 'audio_path': audio_path, 'audio_filename': filename})
        raise ValueError(error_msg)
    print(f"[TASKS] Audio file validated: {validation_result.get('file_size_mb', 0):.2f} MB")
    
    time.sleep(1)  # Reducido de 2 a 1
    
    # PASO 1: Realizar diarización ANTES de la transcripción
    diarization_result = None
    aligned_transcription = None
    diarization_summary = ""
    
    # Forzar recarga del config para asegurar que tenga la última versión
    # IMPORTANTE: Hacer force_reload para que recargue el config.json actualizado
    print(f"[TASKS] Requesting config with force_reload=True")
    config = get_config(force_reload=True)
    print(f"[TASKS] Config reloaded, checking vllm section...")
    
    # Debug: Verificar configuración de vLLM al inicio de la tarea
    print(f"[TASKS] ===== vLLM Configuration Check (at task start) =====")
    print(f"[TASKS] Config file path: {config.config_path}")
    print(f"[TASKS] Config file exists: {config.config_path.exists()}")
    print(f"[TASKS] Full _config keys: {list(config._config.keys())}")
    
    # Leer directamente del archivo para comparar
    import json
    try:
        with open(config.config_path, 'r', encoding='utf-8') as f:
            direct_file_config = json.load(f)
            print(f"[TASKS] Direct file read - vllm section: {direct_file_config.get('vllm', 'NOT FOUND')}")
            print(f"[TASKS] Direct file read - all keys: {list(direct_file_config.keys())}")
    except Exception as e:
        print(f"[TASKS] Error reading config file directly: {e}")
    
    vllm_config_raw = config._config.get('vllm', {})
    print(f"[TASKS] Raw vllm config from _config: {vllm_config_raw}")
    print(f"[TASKS] vllm_config_raw type: {type(vllm_config_raw)}")
    print(f"[TASKS] vllm_config_raw is empty: {not bool(vllm_config_raw)}")
    if vllm_config_raw:
        print(f"[TASKS] vllm.enabled value: {vllm_config_raw.get('enabled', 'NOT SET')} (type: {type(vllm_config_raw.get('enabled'))})")
    else:
        print(f"[TASKS] WARNING: vllm section is empty or not found!")
        # Intentar leer directamente del archivo para debug
        import json
        try:
            with open(config.config_path, 'r', encoding='utf-8') as f:
                direct_config = json.load(f)
                print(f"[TASKS] Direct file read - all keys: {list(direct_config.keys())}")
                if 'vllm' in direct_config:
                    print(f"[TASKS] vllm found in direct file read: {direct_config.get('vllm')}")
                    print(f"[TASKS] vllm keys: {list(direct_config.get('vllm', {}).keys())}")
                else:
                    print(f"[TASKS] vllm NOT found in direct file read. Available keys: {list(direct_config.keys())}")
                    # Buscar si hay alguna variación del nombre
                    for key in direct_config.keys():
                        if 'vllm' in key.lower() or 'llm' in key.lower():
                            print(f"[TASKS] Found similar key: {key} = {direct_config[key]}")
        except Exception as e:
            print(f"[TASKS] Error reading config file directly: {e}")
            import traceback
            traceback.print_exc()
    print(f"[TASKS] config.use_vllm computed: {config.use_vllm} (type: {type(config.use_vllm)})")
    print(f"[TASKS] VLLM_AVAILABLE: {VLLM_AVAILABLE}")
    print(f"[TASKS] get_minutes_of_meeting_vllm available: {get_minutes_of_meeting_vllm is not None}")
    print(f"[TASKS] =====================================================")
    task_id = str(self.request.id) if hasattr(self.request, 'id') else f"task_{int(time.time())}"
    
    # MEJORA: Cargar checkpoint de diarización si existe
    diarization_checkpoint = load_checkpoint(task_id, 'diarization')
    if diarization_checkpoint:
        print("[TASKS] Loaded diarization from checkpoint")
        diarization_result = diarization_checkpoint.get('diarization_result')
    
    # Verificar si la diarización está habilitada en el workflow
    if config.is_workflow_step_enabled('diarization') and not diarization_result:
        metrics.start_step('diarization')
        try:
            print("[TASKS] Step 1: Performing speaker diarization (BEFORE transcription)...")
            print(f"[TASKS] Diarization method: {config.diarization_method}")
            print(f"[TASKS] Using resemblyzer (COMPLETELY OFFLINE, no internet required)")
            
            self.update_state(state='PROGRESS', meta={'info': 'Performing speaker diarization...', 'audio_path': audio_path, 'audio_filename': filename})
            
            diarization_result = perform_diarization(audio_path)
            
            if diarization_result:
                # MEJORA: Validar y mejorar diarización
                is_valid, msg, details = validate_diarization(diarization_result)
                if not is_valid:
                    print(f"[TASKS] WARNING: Diarization validation failed: {msg}")
                    print(f"[TASKS] Diarization details: {details}")
                    # Continuar pero con advertencia
                else:
                    print(f"[TASKS] Diarization validated: {msg}")
                
                # MEJORA DE CALIDAD: Mejorar diarización
                # Nota: text aún no existe (la diarización se hace antes de la transcripción)
                print("[TASKS] Improving diarization quality...")
                try:
                    diarization_result, quality_improvements = validate_and_improve_diarization(diarization_result, None)
                    if quality_improvements.get('improvements'):
                        print(f"[TASKS] Diarization quality improvements applied: {quality_improvements.get('improvements')}")
                        print(f"[TASKS] Segments removed: {quality_improvements.get('segments_removed', 0)}")
                    else:
                        print("[TASKS] No diarization quality improvements needed")
                except Exception as e:
                    print(f"[TASKS] WARNING: Error improving diarization quality: {e}")
                    # Continuar con diarización original
                
                print(f"[TASKS] Diarization completed: {diarization_result.get('total_speakers', 0)} speakers, {len(diarization_result.get('segments', []))} segments")
                
                # MEJORA: Guardar checkpoint
                save_checkpoint(task_id, 'diarization', {'diarization_result': diarization_result})
            else:
                print(f"[TASKS] Diarization returned None, continuing without diarization")
                diarization_result = None
                aligned_transcription = None
            
            metrics.end_step('diarization')
            clear_memory_cache()
            
        except Exception as e:
            print(f"[TASKS] ERROR in diarization: {e}")
            import traceback
            traceback.print_exc()
            print(f"[TASKS] Continuing without diarization. Check:")
            print(f"[TASKS]   1. Is resemblyzer installed? (pip install resemblyzer)")
            print(f"[TASKS]   2. Is scipy installed? (pip install scipy)")
            print(f"[TASKS]   3. Is scikit-learn installed? (pip install scikit-learn)")
            # Continuar sin diarización si falla
            diarization_result = None
            aligned_transcription = None
            metrics.end_step('diarization')
    else:
        if diarization_result:
            print("[TASKS] Using diarization from checkpoint")
        else:
            print("[TASKS] Diarization disabled in configuration (set diarization.enabled=true to enable)")
    
    # PASO 2: Realizar transcripción con Whisper
    metrics.start_step('transcription')
    
    # MEJORA: Cargar checkpoint de transcripción si existe
    transcription_checkpoint = load_checkpoint(task_id, 'transcription')
    if transcription_checkpoint:
        print("[TASKS] Loaded transcription from checkpoint")
        text = transcription_checkpoint.get('text', '')
    else:
        print("[TASKS] Step 2: Transcribing audio with Whisper...")
        self.update_state(state='PROGRESS', meta={'info': 'Transcribing audio...', 'audio_path': audio_path, 'audio_filename': filename})
        time.sleep(1)  # Reducido de 2 a 1
        
        # MEJORA: Retry logic para transcripción
        @retry_on_failure(max_retries=3, backoff_factor=2.0)
        def transcribe_with_retry():
            return get_speech_transcription(audio_path)
        
        text = transcribe_with_retry()
        
        # MEJORA: Guardar checkpoint de transcripción
        if text:
            save_checkpoint(task_id, 'transcription', {'text': text})
    
    # MEJORA: Validar transcripción
    print("[TASKS] Validating transcription...")
    # Intentar obtener duración del audio (aproximada)
    audio_duration = None
    try:
        import librosa
        audio_duration = librosa.get_duration(path=audio_path)
    except ImportError:
        # librosa no está instalado, continuar sin duración
        pass
    except Exception as e:
        print(f"[TASKS] Could not get audio duration: {e}")
        pass
    
    is_valid, msg, details = validate_transcription(text, audio_duration)
    if not is_valid:
        error_msg = f"Transcription validation failed: {msg}. Details: {details}"
        print(f"[TASKS] ERROR: {error_msg}")
        # No fallar completamente, pero advertir
        print(f"[TASKS] WARNING: Continuing with invalid transcription. This may affect downstream tasks.")
    else:
        print(f"[TASKS] Transcription validated: {msg}")
        print(f"[TASKS] Transcription details: {details}")
    
    # MEJORA DE CALIDAD: Post-procesamiento de transcripción
    print("[TASKS] Improving transcription quality...")
    try:
        text, quality_improvements = improve_transcription_quality(text)
        if quality_improvements.get('improvements'):
            print(f"[TASKS] Transcription quality improvements applied: {quality_improvements.get('improvements')}")
            print(f"[TASKS] Characters removed: {quality_improvements.get('characters_removed', 0)}")
        else:
            print("[TASKS] No transcription quality improvements needed")
    except Exception as e:
        print(f"[TASKS] WARNING: Error improving transcription quality: {e}")
        # Continuar con transcripción original
    
    metrics.end_step('transcription')
    clear_memory_cache()
    
    # Si tenemos diarización, alinear la transcripción con los segmentos
    if diarization_result:
        try:
            print("[TASKS] Aligning transcription with diarization segments...")
            aligned_transcription = align_transcription_with_diarization(
                text, 
                diarization_result
            )
            
            # Generar resumen de diarización
            diarization_summary = get_diarization_summary(diarization_result)
            
            if aligned_transcription:
                print(f"[TASKS] Transcription aligned with {len(aligned_transcription)} diarization segments")
            else:
                print(f"[TASKS] Could not align transcription (aligned_transcription is None)")
        except Exception as e:
            print(f"[TASKS] ERROR aligning transcription with diarization: {e}")
            import traceback
            traceback.print_exc()
            aligned_transcription = None
    
    self.update_state(state='PROGRESS', meta={'info': 'Diarization completed, Extracting entities...', 'audio_path': audio_path, 'audio_filename': filename})
    time.sleep(2)
    
    # PASO 0: Extracción de entidades y conceptos (si está habilitado)
    entities_result = None
    if config.is_workflow_step_enabled('entity_extraction'):
        try:
            print("[TASKS] Step 0: Extracting entities and concepts...")
            print(f"[TASKS] Transcription text length: {len(text)} characters")
            
            # Importar extract_entities usando importlib (más robusto para Celery)
            import importlib.util
            _module_dir = os.path.dirname(os.path.abspath(__file__))
            extract_entities_file = os.path.join(_module_dir, 'extract_entities.py')
            
            if os.path.exists(extract_entities_file):
                print(f"[TASKS] Loading extract_entities from: {extract_entities_file}")
                spec = importlib.util.spec_from_file_location("extract_entities", extract_entities_file)
                if spec and spec.loader:
                    extract_entities_module = importlib.util.module_from_spec(spec)
                    spec.loader.exec_module(extract_entities_module)
                    extract_entities = extract_entities_module.extract_entities
                    format_entities_summary = extract_entities_module.format_entities_summary
                    print("[TASKS] extract_entities module loaded successfully")
                else:
                    raise ImportError(f"Could not load spec from {extract_entities_file}")
            else:
                raise FileNotFoundError(f"extract_entities.py not found at {extract_entities_file}")
            
            # Obtener configuración de extracción de entidades
            model_name = config.entity_extraction_model
            include_custom = config.entity_extraction_include_custom
            
            print(f"[TASKS] Using SpaCy model: {model_name}")
            print(f"[TASKS] Custom extraction enabled: {include_custom}")
            
            entities_result = extract_entities(
                text=text,
                model_name=model_name,
                include_custom=include_custom
            )
            
            if entities_result:
                # MEJORA DE CALIDAD: Mejorar extracción de entidades
                print("[TASKS] Improving entity extraction quality...")
                try:
                    entities_result, quality_improvements = improve_entity_extraction_quality(entities_result, text)
                    if quality_improvements.get('improvements'):
                        print(f"[TASKS] Entity extraction quality improvements applied: {quality_improvements.get('improvements')}")
                    else:
                        print("[TASKS] No entity extraction quality improvements needed")
                except Exception as e:
                    print(f"[TASKS] WARNING: Error improving entity extraction quality: {e}")
                    # Continuar con entidades originales
                
                summary_stats = entities_result.get('summary', {})
                print(f"[TASKS] Entity extraction completed: {summary_stats.get('total_entities', 0)} standard entities, "
                      f"{summary_stats.get('total_custom_entities', 0)} custom financial entities")
            else:
                print("[TASKS] WARNING: Entity extraction returned None")
                
        except Exception as e:
            print(f"[TASKS] ERROR in entity extraction: {e}")
            import traceback
            traceback.print_exc()
            print(f"[TASKS] Continuing without entity extraction. Check:")
            print(f"[TASKS]   1. Is extract_entities.py in the same directory as tasks.py?")
            print(f"[TASKS]   2. Is spacy installed? (pip install spacy)")
            print(f"[TASKS]   3. Is the Spanish model installed? (python -m spacy download es_core_news_lg)")
            # Continuar sin entidades si falla
            entities_result = None
    else:
        print("[TASKS] Entity extraction disabled in workflow configuration")
        entities_result = None
    
    self.update_state(state='PROGRESS', meta={'info': 'Entity extraction completed, Analyzing sentiment...', 'audio_path': audio_path, 'audio_filename': filename})
    time.sleep(2)
    
    # PASO 1: Análisis de sentimiento (texto + audio)
    sentiment_result = None
    if config.is_workflow_step_enabled('sentiment_analysis'):
        print("[TASKS] Step 1: Analyzing sentiment (text + audio)...")
        
        # Obtener configuración de sentimiento
        sentiment_config = config._config.get('workflow', {}).get('steps', {}).get('sentiment_analysis', {})
        sentiment_method = sentiment_config.get('method', 'hybrid')  # 'text', 'audio', 'hybrid'
        text_weight = sentiment_config.get('text_weight', 0.5)
        audio_weight = sentiment_config.get('audio_weight', 0.5)
        
        text_sentiment = None
        audio_sentiment = None
        
        # Análisis de sentimiento desde texto (FinBERT)
        if sentiment_method in ['text', 'hybrid']:
            print("[TASKS] Analyzing sentiment from transcription...")
            print(f"[TASKS] Transcription text length: {len(text)} characters")
            print(f"[TASKS] Transcription preview: {text[:200]}...")
            
            try:
                # Importar FinBERT para análisis de sentimiento
                import importlib.util
                _module_dir = os.path.dirname(os.path.abspath(__file__))
                finbert_file = os.path.join(_module_dir, 'classify_finbert.py')
                
                if os.path.exists(finbert_file):
                    spec = importlib.util.spec_from_file_location("classify_finbert", finbert_file)
                    if spec and spec.loader:
                        classify_finbert_module = importlib.util.module_from_spec(spec)
                        spec.loader.exec_module(classify_finbert_module)
                        finbert_classify = classify_finbert_module.classify_transcription
                        
                        finbert_result = finbert_classify(text)
                        if finbert_result and finbert_result.get('sentiment'):
                            text_sentiment = finbert_result.get('sentiment')
                            print(f"[TASKS] Text sentiment: {text_sentiment.get('label', 'unknown')} (score: {text_sentiment.get('score', 0.0):.4f})")
                        else:
                            print("[TASKS] WARNING: FinBERT did not return sentiment information")
                else:
                    print("[TASKS] WARNING: classify_finbert.py not found, skipping text sentiment analysis")
            except Exception as e:
                print(f"[TASKS] ERROR in text sentiment analysis: {e}")
                import traceback
                traceback.print_exc()
                text_sentiment = None
        
        # Análisis de sentimiento desde audio (prosodia)
        if sentiment_method in ['audio', 'hybrid']:
            print("[TASKS] Analyzing sentiment from audio (prosodic features)...")
            print(f"[TASKS] Audio path: {audio_path}")
            
            try:
                # Importar módulo de análisis de audio
                import importlib.util
                _module_dir = os.path.dirname(os.path.abspath(__file__))
                audio_sentiment_file = os.path.join(_module_dir, 'audio_sentiment.py')
                
                if os.path.exists(audio_sentiment_file):
                    spec = importlib.util.spec_from_file_location("audio_sentiment", audio_sentiment_file)
                    if spec and spec.loader:
                        audio_sentiment_module = importlib.util.module_from_spec(spec)
                        spec.loader.exec_module(audio_sentiment_module)
                        analyze_audio = audio_sentiment_module.analyze_audio_sentiment
                        
                        audio_sentiment = analyze_audio(audio_path)
                        if audio_sentiment:
                            print(f"[TASKS] Audio sentiment: {audio_sentiment.get('label', 'unknown')} (score: {audio_sentiment.get('score', 0.0):.4f})")
                        else:
                            print("[TASKS] WARNING: Audio sentiment analysis did not return results")
                else:
                    print("[TASKS] WARNING: audio_sentiment.py not found, skipping audio sentiment analysis")
            except Exception as e:
                print(f"[TASKS] ERROR in audio sentiment analysis: {e}")
                import traceback
                traceback.print_exc()
                audio_sentiment = None
        
        # Combinar resultados según el método
        if sentiment_method == 'hybrid' and text_sentiment and audio_sentiment:
            try:
                import importlib.util
                _module_dir = os.path.dirname(os.path.abspath(__file__))
                audio_sentiment_file = os.path.join(_module_dir, 'audio_sentiment.py')
                
                if os.path.exists(audio_sentiment_file):
                    spec = importlib.util.spec_from_file_location("audio_sentiment", audio_sentiment_file)
                    if spec and spec.loader:
                        audio_sentiment_module = importlib.util.module_from_spec(spec)
                        spec.loader.exec_module(audio_sentiment_module)
                        combine_sentiment = audio_sentiment_module.combine_text_and_audio_sentiment
                        
                        sentiment_result = combine_sentiment(
                            text_sentiment=text_sentiment,
                            audio_sentiment=audio_sentiment,
                            text_weight=text_weight,
                            audio_weight=audio_weight
                        )
                        print(f"[TASKS] Combined sentiment: {sentiment_result.get('label', 'unknown')} (score: {sentiment_result.get('score', 0.0):.4f})")
            except Exception as e:
                print(f"[TASKS] ERROR combining sentiment: {e}")
                # Fallback a texto si falla la combinación
                sentiment_result = text_sentiment
        elif sentiment_method == 'text' and text_sentiment:
            sentiment_result = text_sentiment
        elif sentiment_method == 'audio' and audio_sentiment:
            sentiment_result = audio_sentiment
        elif text_sentiment:  # Fallback a texto si está disponible
            sentiment_result = text_sentiment
        elif audio_sentiment:  # Fallback a audio si está disponible
            sentiment_result = audio_sentiment
        else:
            print("[TASKS] WARNING: No sentiment analysis results available")
            sentiment_result = None
    else:
        print("[TASKS] Sentiment analysis disabled in workflow configuration")
        sentiment_result = None
    
    # Clasificación de categorías se hará DESPUÉS del summary (ver más abajo)
    # Inicializar variables de clasificación antes de usarlas
    classification_result = None
    classification_label = 'pending'
    classification_score = 0.0
    classification_confidence = 'low'
    classification_model_type = 'pending'
    
    self.update_state(state='PROGRESS', meta={
        'info': 'Transcription completed, generating summary...', 
        'classification': None,
        'audio_path': audio_path, 
        'audio_filename': filename
    })
    time.sleep(2)
    
    # Generar summary si está habilitado
    minutes_of_meeting = ""
    if config.is_workflow_step_enabled('summary'):
        print("Starting summary generation...")
        # Si tenemos diarización, incluir información de hablantes en el summary
        summary_text = text
        speaker_note = ""
        # Manejar aligned_transcription - puede ser lista o dict (compatibilidad)
        if aligned_transcription:
            if isinstance(aligned_transcription, list):
                # aligned_transcription es una lista de segmentos
                # Usar texto segmentado por hablantes para mejor contexto
                # Crear texto con etiquetas de hablantes
                segments_with_speakers = []
                speakers_set = set()
                
                for segment in aligned_transcription:
                    if isinstance(segment, dict):
                        speaker = segment.get('speaker', 'UNKNOWN')
                        seg_text = segment.get('text', '')
                        if speaker:
                            speakers_set.add(speaker)
                        if seg_text:
                            segments_with_speakers.append(f"[{speaker}]: {seg_text}")
                
                if segments_with_speakers:
                    summary_text = "\n\n".join(segments_with_speakers)
                    speakers_list = sorted(list(speakers_set))
                    speaker_note = f"The conversation includes {len(speakers_list)} speakers identified as {', '.join(speakers_list)}. "
                    print(f"[TASKS] Using diarized transcription for summary ({len(segments_with_speakers)} segments, {len(speakers_list)} speakers)")
            elif isinstance(aligned_transcription, dict):
                # Formato antiguo (dict) - extraer segmentos si existen
                print("[TASKS] WARNING: aligned_transcription is a dict (old format), extracting segments...")
                segments = aligned_transcription.get('segments', [])
                if segments and isinstance(segments, list):
                    segments_with_speakers = []
                    speakers_set = set()
                    for segment in segments:
                        if isinstance(segment, dict):
                            speaker = segment.get('speaker', 'UNKNOWN')
                            seg_text = segment.get('text', '')
                            if speaker:
                                speakers_set.add(speaker)
                            if seg_text:
                                segments_with_speakers.append(f"[{speaker}]: {seg_text}")
                    if segments_with_speakers:
                        summary_text = "\n\n".join(segments_with_speakers)
                        speakers_list = sorted(list(speakers_set))
                        speaker_note = f"The conversation includes {len(speakers_list)} speakers identified as {', '.join(speakers_list)}. "
                        print(f"[TASKS] Using diarized transcription for summary ({len(segments_with_speakers)} segments, {len(speakers_list)} speakers)")
        
        # Elegir entre vLLM y Ollama según configuración
        # (Las variables globales ya están declaradas al inicio de la función)
        
        # Guardar valores actuales en variables locales para evitar problemas
        current_vllm_available = VLLM_AVAILABLE
        current_get_minutes = get_minutes_of_meeting_vllm
        
        use_vllm = config.use_vllm
        vllm_config_raw = config._config.get('vllm', {})
        print(f"[TASKS] ===== vLLM Configuration Check (summary) =====")
        print(f"[TASKS]   - vllm section exists in config.json: {bool(vllm_config_raw)}")
        print(f"[TASKS]   - vllm section content: {vllm_config_raw}")
        print(f"[TASKS]   - vllm.enabled in config.json: {vllm_config_raw.get('enabled', 'NOT SET')} (type: {type(vllm_config_raw.get('enabled')) if 'enabled' in vllm_config_raw else 'N/A'})")
        print(f"[TASKS]   - config.use_vllm (computed): {use_vllm} (type: {type(use_vllm)})")
        print(f"[TASKS]   - VLLM_AVAILABLE (module level): {current_vllm_available}")
        print(f"[TASKS]   - get_minutes_of_meeting_vllm available (module level): {current_get_minutes is not None}")
        
        # Si VLLM no está disponible pero use_vllm=True, intentar importar de nuevo
        # (puede ser que el worker no haya cargado los módulos correctamente)
        current_get_next_steps = get_next_steps_recommendations_vllm
        current_get_priority = get_priority_recommendations_vllm
        
        print(f"[TASKS] Current state before retry: VLLM_AVAILABLE={current_vllm_available}, get_minutes={current_get_minutes is not None}")
        
        if use_vllm and not current_vllm_available:
            print(f"[TASKS] WARNING: use_vllm=True but VLLM_AVAILABLE=False. Attempting to re-import vLLM modules...")
            print(f"[TASKS] Current working directory: {os.getcwd()}")
            print(f"[TASKS] Python path (first 3): {sys.path[:3]}")
            
            try:
                # Verificar que los archivos existan
                current_dir = os.path.dirname(os.path.abspath(__file__))
                summary_vllm_path = os.path.join(current_dir, 'summary_vllm.py')
                recommendations_vllm_path = os.path.join(current_dir, 'recommendations_vllm.py')
                
                print(f"[TASKS] Checking files:")
                print(f"[TASKS]   - summary_vllm.py exists: {os.path.exists(summary_vllm_path)} at {summary_vllm_path}")
                print(f"[TASKS]   - recommendations_vllm.py exists: {os.path.exists(recommendations_vllm_path)} at {recommendations_vllm_path}")
                
                # Intentar importar de nuevo dentro del worker
                print(f"[TASKS] Attempting to import summary_vllm...")
                from summary_vllm import get_minutes_of_meeting_vllm as _get_minutes_vllm
                print(f"[TASKS] ✓ summary_vllm imported successfully")
                
                print(f"[TASKS] Attempting to import recommendations_vllm...")
                from recommendations_vllm import get_next_steps_recommendations_vllm as _get_next_steps_vllm
                from recommendations_vllm import get_priority_recommendations_vllm as _get_priority_vllm
                print(f"[TASKS] ✓ recommendations_vllm imported successfully")
                
                # Actualizar las variables globales
                VLLM_AVAILABLE = True
                get_minutes_of_meeting_vllm = _get_minutes_vllm
                get_next_steps_recommendations_vllm = _get_next_steps_vllm
                get_priority_recommendations_vllm = _get_priority_vllm
                
                current_vllm_available = True
                current_get_minutes = get_minutes_of_meeting_vllm
                current_get_next_steps = get_next_steps_recommendations_vllm
                current_get_priority = get_priority_recommendations_vllm
                
                print(f"[TASKS] ✓ Successfully imported vLLM modules on retry")
                print(f"[TASKS] Updated state: VLLM_AVAILABLE={VLLM_AVAILABLE}, get_minutes={current_get_minutes is not None}")
            except ImportError as e:
                print(f"[TASKS] ✗ ImportError importing vLLM modules on retry: {e}")
                import traceback
                traceback.print_exc()
            except Exception as e:
                print(f"[TASKS] ✗ Failed to import vLLM modules on retry: {e}")
                import traceback
                traceback.print_exc()
        
        print(f"[TASKS]   - VLLM_AVAILABLE (after retry): {current_vllm_available}")
        print(f"[TASKS]   - get_minutes_of_meeting_vllm available (after retry): {current_get_minutes is not None}")
        print(f"[TASKS] ===============================================")
        
        if use_vllm and current_vllm_available and current_get_minutes:
            print("[TASKS] Using vLLM for summary generation")
            minutes_of_meeting = current_get_minutes(summary_text, speaker_note=speaker_note)
        else:
            print("[TASKS] Using Ollama for summary generation")
            if not use_vllm:
                print("[TASKS] Reason: vLLM not enabled in config")
            elif not VLLM_AVAILABLE:
                print("[TASKS] Reason: VLLM modules not available")
            elif not get_minutes_of_meeting_vllm:
                print("[TASKS] Reason: get_minutes_of_meeting_vllm function not available")
            minutes_of_meeting = get_minutes_of_meeting(summary_text, speaker_note=speaker_note)
        print(f"Summary generated successfully. Length: {len(minutes_of_meeting)}")
        print(f"Summary preview: {minutes_of_meeting[:200]}...")
        
        # MEJORA DE CALIDAD: Validar calidad del resumen
        print("[TASKS] Validating summary quality...")
        try:
            is_valid, msg, details = validate_summary_quality(minutes_of_meeting, text)
            if not is_valid:
                print(f"[TASKS] WARNING: Summary quality validation failed: {msg}")
                print(f"[TASKS] Summary quality details: {details}")
            else:
                print(f"[TASKS] Summary quality validated: {msg}")
                print(f"[TASKS] Summary quality details: {details}")
        except Exception as e:
            print(f"[TASKS] WARNING: Error validating summary quality: {e}")
    else:
        print("[TASKS] Summary generation disabled in workflow configuration")
        minutes_of_meeting = text  # Usar transcripción como fallback
    
    # PASO 2: Aplicar zero-shot classification sobre el SUMMARY (no sobre la transcripción)
    metrics.start_step('classification')
    
    classification_result = None
    classification_label = 'unknown'
    classification_score = 0.0
    classification_confidence = 'low'
    classification_model_type = 'zero-shot'
    
    if config.is_workflow_step_enabled('category_classification'):
        print("[TASKS] Step 2: Classifying summary with zero-shot...")
        print(f"[TASKS] Summary text length: {len(minutes_of_meeting)} characters")
        
        try:
            # Usar zero-shot sobre el summary para mejor clasificación de categorías
            from classify_transcription import classify_transcription as classify_zero_shot
            
            # MEJORA: Retry logic para clasificación
            @retry_on_failure(max_retries=2, backoff_factor=1.5)
            def classify_with_retry():
                return classify_zero_shot(minutes_of_meeting)
            
            # Clasificar el summary (no la transcripción completa)
            classification_result = classify_with_retry()
            
            # Si el resultado incluye información de FinBERT, reemplazarla con nuestro sentimiento
            if sentiment_result:
                classification_result['sentiment'] = sentiment_result
                classification_result['model_type'] = 'hybrid_sentiment_from_transcription_zero-shot_from_summary'
            else:
                classification_result['model_type'] = 'zero-shot_from_summary'
            
            classification_label = classification_result.get('label', 'unknown')
            classification_score = classification_result.get('score', 0.0)
            classification_confidence = classification_result.get('confidence', 'low')
            classification_model_type = classification_result.get('model_type', 'zero-shot')
            
            # MEJORA: Validar resultado de clasificación
            is_valid, msg = validate_classification_result(classification_result, text)
            if not is_valid:
                print(f"[TASKS] WARNING: Classification validation failed: {msg}")
                print(f"[TASKS] Classification result: {classification_result}")
            else:
                print(f"[TASKS] Classification validated: {msg}")
            
            # MEJORA DE CALIDAD: Validar calidad de clasificación (checks adicionales)
            print("[TASKS] Validating classification quality...")
            try:
                is_quality_valid, quality_msg, quality_details = validate_classification_quality(classification_result, text)
                if not is_quality_valid:
                    print(f"[TASKS] WARNING: Classification quality validation failed: {quality_msg}")
                    print(f"[TASKS] Classification quality details: {quality_details}")
                else:
                    print(f"[TASKS] Classification quality validated: {quality_msg}")
            except Exception as e:
                print(f"[TASKS] WARNING: Error validating classification quality: {e}")
            
            print(f"[TASKS] Classification completed: {classification_label} (confidence: {classification_confidence}, score: {classification_score:.4f}, model: {classification_model_type})")
            if sentiment_result:
                print(f"[TASKS] Sentiment from transcription: {sentiment_result.get('label', 'unknown')} (score: {sentiment_result.get('score', 0.0):.4f})")
        except Exception as e:
            print(f"[TASKS] ERROR in classification: {e}")
            import traceback
            traceback.print_exc()
            # Continuar con clasificación por defecto si falla
            classification_result = {
                'label': 'unknown',
                'score': 0.0,
                'all_scores': {},
                'confidence': 'low',
                'model_type': 'unknown',
                'error': str(e)
            }
            if sentiment_result:
                classification_result['sentiment'] = sentiment_result
            classification_label = 'unknown'
            classification_score = 0.0
            classification_confidence = 'low'
            classification_model_type = 'unknown'
            print(f"[TASKS] Using default classification due to error")
        
        metrics.end_step('classification')
        clear_memory_cache()
    else:
        print("[TASKS] Category classification disabled in workflow configuration")
        classification_result = {
            'label': 'unknown',
            'score': 0.0,
            'all_scores': {},
            'confidence': 'low',
            'model_type': 'disabled',
            'description': 'Classification disabled in workflow'
        }
        if sentiment_result:
            classification_result['sentiment'] = sentiment_result
        metrics.end_step('classification')
        clear_memory_cache()
    
    # Update state after summary and classification
    self.update_state(state='PROGRESS', meta={
        'info': 'Summary and classification completed, generating recommendations...', 
        'summary': minutes_of_meeting,
        'audio_path': audio_path, 
        'audio_filename': filename
    })
    time.sleep(5)
    
    # Generar recommendations y priority_items si están habilitados
    next_steps = ""
    priority_items = ""
    
    if config.is_workflow_step_enabled('recommendations'):
        try:
            print("Generating next steps recommendations...")
            # Elegir entre vLLM y Ollama según configuración
            use_vllm = config.use_vllm
            if use_vllm and VLLM_AVAILABLE and get_next_steps_recommendations_vllm:
                print("[TASKS] Using vLLM for recommendations")
                next_steps = get_next_steps_recommendations_vllm(minutes_of_meeting)
            else:
                print("[TASKS] Using Ollama for recommendations")
                if not use_vllm:
                    print("[TASKS] Reason: vLLM not enabled in config")
                elif not VLLM_AVAILABLE:
                    print("[TASKS] Reason: VLLM modules not available")
                elif not get_next_steps_recommendations_vllm:
                    print("[TASKS] Reason: get_next_steps_recommendations_vllm function not available")
                next_steps = get_next_steps_recommendations(minutes_of_meeting)
            print(f"Next steps generated successfully. Length: {len(next_steps)}")
            
            # MEJORA DE CALIDAD: Validar calidad de recomendaciones
            print("[TASKS] Validating recommendations quality...")
            try:
                is_valid, msg, details = validate_recommendations_quality(next_steps, minutes_of_meeting, classification_label)
                if not is_valid:
                    print(f"[TASKS] WARNING: Recommendations quality validation failed: {msg}")
                    print(f"[TASKS] Recommendations quality details: {details}")
                else:
                    print(f"[TASKS] Recommendations quality validated: {msg}")
            except Exception as e:
                print(f"[TASKS] WARNING: Error validating recommendations quality: {e}")
        except Exception as e:
            print(f"[TASKS] ERROR generating recommendations: {e}")
            import traceback
            traceback.print_exc()
            next_steps = "[Error generating recommendations]"
    else:
        print("[TASKS] Recommendations disabled in workflow configuration")
        next_steps = "[Recommendations disabled]"
    
    # Variable para almacenar clasificación de Ollama
    ollama_classification_result = None
    
    if config.is_workflow_step_enabled('priority_items'):
        try:
            print("Generating priority recommendations and LLM classification...")
            # Elegir entre vLLM y Ollama según configuración
            use_vllm = config.use_vllm
            if use_vllm and VLLM_AVAILABLE and get_priority_recommendations_vllm:
                print("[TASKS] Using vLLM for priority recommendations and classification")
                priority_result = get_priority_recommendations_vllm(minutes_of_meeting)
            else:
                print("[TASKS] Using Ollama for priority recommendations and classification")
                if not use_vllm:
                    print("[TASKS] Reason: vLLM not enabled in config")
                elif not VLLM_AVAILABLE:
                    print("[TASKS] Reason: VLLM modules not available")
                elif not get_priority_recommendations_vllm:
                    print("[TASKS] Reason: get_priority_recommendations_vllm function not available")
                priority_result = get_priority_recommendations(minutes_of_meeting)
            
            # Manejar respuesta nueva (dict) o antigua (str) para backward compatibility
            if isinstance(priority_result, dict):
                priority_items = priority_result.get('priority_items', '')
                ollama_classification_result = priority_result.get('ollama_classification')
                
                if ollama_classification_result:
                    print(f"[TASKS] Ollama classification: {ollama_classification_result.get('label', 'unknown')} (confidence: {ollama_classification_result.get('confidence', 'unknown')})")
                    print(f"[TASKS] Ollama reasoning: {ollama_classification_result.get('reasoning', 'N/A')[:100]}...")
                else:
                    print("[TASKS] WARNING: Ollama did not return classification")
            else:
                # Formato antiguo (solo string)
                priority_items = priority_result
                print("[TASKS] WARNING: Priority result is in old format (string), classification not available")
            
            print(f"Priority items generated successfully. Length: {len(priority_items)}")
        except Exception as e:
            print(f"[TASKS] ERROR generating priority items: {e}")
            import traceback
            traceback.print_exc()
            priority_items = "[Error generating priority items]"
            ollama_classification_result = None
    else:
        print("[TASKS] Priority items disabled in workflow configuration")
        priority_items = "[Priority items disabled]"
        ollama_classification_result = None
    
    print("All recommendations generated successfully!")
    
    # Update state after recommendations
    self.update_state(state='PROGRESS', meta={
        'info': 'Recommendations completed, finalizing...', 
        'summary': minutes_of_meeting,
        'recommendations': next_steps,
        'priority_items': priority_items,
        'audio_path': audio_path, 
        'audio_filename': filename
    })
    time.sleep(5)

    #minutes_of_meeting = """Title 1: Perspective on Audience Engagement
    #- The speaker emphasizes their indifference toward physical audience reception, focusing instead on online reactions.
    #- Internet views are deemed more crucial as they increase visibility and sharing of content.

#Title 2: Impact of Digital Media on Attention Spans
#    - The speaker acknowledges the decline in attention spans due to digital media\'s influence since 2009."""
    
    #self.update_state(state='SUCCESS', meta={'info': 'Summary Ready.', 'summary': minutes_of_meeting, 'audio_path': audio_path, 'audio_filename': filename})
    #time.sleep(10)

    # Generate recommendations based on the summary
    #next_steps = get_next_steps_recommendations(minutes_of_meeting)
    #priority_items = get_priority_recommendations(minutes_of_meeting)

    # Mock recommendations for testing

    self.update_state(state='SUCCESS', meta={
        'info': 'Summary and Recommendations Ready.',
        'classification': classification_result,
        'summary': minutes_of_meeting,
        'recommendations': next_steps,
        'priority_items': priority_items,
        'audio_path': audio_path,
        'audio_filename': filename
    })
    time.sleep(10)

    print("Preparing final return...")
    result = {
        'classification': classification_result,
        'ollama_classification': ollama_classification_result,  # Nueva: clasificación de Ollama
        'summary': minutes_of_meeting,
        'recommendations': next_steps,
        'priority_items': priority_items,
        'audio_path': audio_path,
        'audio_filename': filename
    }
    print(f"Final result prepared. Summary length: {len(minutes_of_meeting)}, Recommendations length: {len(next_steps)}, Priority length: {len(priority_items)}")
    
    # Guardar resultados en disco
    print("[SAVE] Attempting to save results to disk...")
    print(f"[SAVE] Audio path: {audio_path}")
    print(f"[SAVE] Filename: {filename}")
    print(f"[SAVE] Transcription length: {len(text)} characters")
    print(f"[SAVE] Transcription preview (first 200 chars): {text[:200]}...")
    print(f"[SAVE] Transcription preview (last 200 chars): ...{text[-200:]}")
    print(f"[SAVE] Summary length: {len(minutes_of_meeting)} characters")
    print(f"[SAVE] Recommendations length: {len(next_steps)} characters")
    print(f"[SAVE] Priority items length: {len(priority_items)} characters")
    
    # Verificar que el texto de transcripción no esté vacío o truncado
    if not text or len(text.strip()) == 0:
        print("[SAVE] WARNING: Transcription text is empty!")
    if len(text) < 50:
        print(f"[SAVE] WARNING: Transcription seems very short ({len(text)} chars), might be truncated")
    
    try:
        saved_path = save_results_to_disk(
            audio_path=audio_path,
            filename=filename,
            transcription=text,  # Asegurar que se pasa el texto completo
            classification_result=classification_result,
            ollama_classification_result=ollama_classification_result,  # Nueva: clasificación de Ollama
            sentiment_result=sentiment_result,  # Nueva: análisis de sentimiento (texto + audio)
            summary=minutes_of_meeting,
            recommendations=next_steps,
            priority_items=priority_items,
            diarization_result=diarization_result,
            aligned_transcription=aligned_transcription,
            diarization_summary=diarization_summary,
            entities_result=entities_result
        )
        print(f"[SAVE] Results saved to disk successfully at: {saved_path}")
    except Exception as e:
        print(f"[SAVE] ERROR: Error saving results to disk: {e}")
        print(f"[SAVE] ERROR: Full error details: {str(e)}")
        import traceback
        traceback.print_exc()
        # Continuar aunque falle el guardado
    
    # MEJORA: Finalizar métricas y mostrar resumen
    metrics.end_step('total')
    metrics_summary = metrics.get_summary()
    print(f"[METRICS] Processing completed in {metrics_summary['total_duration']:.2f}s")
    step_durations = [f"{k}: {v.get('duration', 0):.2f}s" for k, v in metrics_summary['steps'].items()]
    print(f"[METRICS] Step durations: {', '.join(step_durations)}")
    
    # Agregar métricas al resultado
    result['metrics'] = metrics_summary
    
    print("Task completed successfully!")
    return result


def save_results_to_disk(audio_path, filename, transcription, classification_result, summary, recommendations, priority_items, diarization_result=None, aligned_transcription=None, diarization_summary="", entities_result=None, ollama_classification_result=None, sentiment_result=None):
    """
    Guarda todos los resultados del procesamiento en un archivo Markdown.
    
    Args:
        audio_path: Ruta del archivo de audio procesado
        filename: Nombre del archivo de audio
        transcription: Texto transcrito del audio
        classification_result: Resultado de la clasificación zero-shot
        summary: Resumen generado por Ollama
        recommendations: Recomendaciones generadas por Ollama
        priority_items: Items prioritarios generados por Ollama
        diarization_result: Resultado de la diarización (opcional)
        aligned_transcription: Transcripción alineada con diarización (opcional)
        diarization_summary: Resumen de diarización (opcional)
        entities_result: Resultado de extracción de entidades (opcional)
        ollama_classification_result: Resultado de clasificación de Ollama (opcional, para comparación)
        sentiment_result: Resultado de análisis de sentimiento (opcional, texto + audio)
    """
    try:
        from config import get_config
        
        print(f"[SAVE] Starting to save results for: {filename}")
        config = get_config()
        results_dir = config.results_directory
        
        print(f"[SAVE] Results directory: {results_dir}")
        print(f"[SAVE] Results directory exists: {results_dir.exists()}")
        
        # Crear directorio si no existe
        results_dir.mkdir(parents=True, exist_ok=True)
        print(f"[SAVE] Results directory created/verified: {results_dir.exists()}")
        
        # Generar nombre de archivo basado en el nombre del audio
        # Remover extensión y agregar timestamp
        audio_name = Path(filename).stem
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_filename = f"{audio_name}_{timestamp}.md"
        output_path = results_dir / output_filename
        
        print(f"[SAVE] Output file: {output_path}")
        
        # Verificar que la transcripción no esté vacía o None
        if transcription is None:
            transcription = "[ERROR: Transcription is None]"
            print("[SAVE] WARNING: Transcription is None, using placeholder")
        elif not isinstance(transcription, str):
            transcription = str(transcription)
            print(f"[SAVE] WARNING: Transcription is not a string, converted to string")
        
        transcription_length = len(transcription)
        print(f"[SAVE] Transcription to save: {transcription_length} characters")
        print(f"[SAVE] Transcription preview (first 300 chars): {transcription[:300]}")
        print(f"[SAVE] Transcription preview (last 300 chars): {transcription[-300:]}")
        
        # Formatear fecha y hora para mostrar
        processed_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        # Preparar información de clasificación
        classification_label = classification_result.get('label', 'unknown')
        classification_score = classification_result.get('score', 0.0)
        classification_confidence = classification_result.get('confidence', 'low')
        classification_description = classification_result.get('description', '')
        classification_model_type = classification_result.get('model_type', 'zero-shot')
        
        # Obtener summary de clasificación (compatible con ambos modelos)
        try:
            from classify_finbert import get_classification_summary as finbert_get_summary
            # Intentar usar el summary específico del modelo
            if classification_model_type.startswith('finbert'):
                classification_summary = finbert_get_summary(classification_result)
            else:
                classification_summary = get_classification_summary(classification_result)
        except ImportError:
            # Si no está disponible FinBERT, usar el summary estándar
            classification_summary = get_classification_summary(classification_result)
        
        # Generar contenido Markdown
        # IMPORTANTE: Usar el texto completo sin truncar
        # Incluir sección de diarización si está disponible
        diarization_section = ""
        if diarization_result and diarization_summary:
            diarization_section = f"""
---

## Speaker Diarization

{diarization_summary}

"""
        
        # Preparar sección de sentimiento si está disponible
        sentiment_section = ""
        if sentiment_result:
            sentiment_label = sentiment_result.get('label', 'unknown')
            sentiment_score = sentiment_result.get('score', 0.0)
            sentiment_confidence = sentiment_result.get('confidence', 'low')
            sentiment_method = sentiment_result.get('method', 'unknown')
            sentiment_all_scores = sentiment_result.get('all_scores', {})
            
            # Información de texto y audio si está disponible
            text_sentiment_info = sentiment_result.get('text_sentiment')
            audio_sentiment_info = sentiment_result.get('audio_sentiment')
            weights = sentiment_result.get('weights', {})
            
            sentiment_section = f"""
**Sentiment Result:**
- **Label**: {sentiment_label}
- **Score**: {sentiment_score:.4f} ({sentiment_score:.2%})
- **Confidence**: {sentiment_confidence}
- **Method**: {sentiment_method}

**All Sentiment Scores:**
{chr(10).join([f"- {label}: {score:.4f} ({score:.2%})" for label, score in sorted(sentiment_all_scores.items(), key=lambda x: x[1], reverse=True)])}
"""
            
            # Agregar detalles de análisis por fuente si es híbrido
            if sentiment_method == 'hybrid_text_audio' and (text_sentiment_info or audio_sentiment_info):
                sentiment_section += "\n**Analysis by Source:**\n\n"
                
                if text_sentiment_info:
                    text_label = text_sentiment_info.get('label', 'unknown')
                    text_score = text_sentiment_info.get('score', 0.0)
                    text_weight = weights.get('text', 0.5)
                    sentiment_section += f"- **Text (FinBERT)**: {text_label} (score: {text_score:.4f}, weight: {text_weight:.2f})\n"
                
                if audio_sentiment_info:
                    audio_label = audio_sentiment_info.get('label', 'unknown')
                    audio_score = audio_sentiment_info.get('score', 0.0)
                    audio_weight = weights.get('audio', 0.5)
                    prosodic_features = audio_sentiment_info.get('prosodic_features', {})
                    sentiment_section += f"- **Audio (Prosodic)**: {audio_label} (score: {audio_score:.4f}, weight: {audio_weight:.2f})\n"
                    
                    # Mostrar características prosódicas
                    if prosodic_features:
                        energy = prosodic_features.get('energy', 0.0)
                        pitch = prosodic_features.get('pitch', 0.0)
                        tempo = prosodic_features.get('tempo', 0.0)
                        speech_ratio = prosodic_features.get('speech_ratio', 0.0)
                        sentiment_section += f"\n  **Prosodic Features:**\n"
                        sentiment_section += f"  - Energy: {energy:.4f}\n"
                        sentiment_section += f"  - Pitch: {pitch:.2f} Hz\n"
                        sentiment_section += f"  - Tempo: {tempo:.2f} words/sec\n"
                        sentiment_section += f"  - Speech Ratio: {speech_ratio:.2%}\n"
            elif sentiment_method == 'text_only' and text_sentiment_info:
                sentiment_section += f"\n*Note: Only text analysis available (FinBERT)*\n"
            elif sentiment_method == 'audio_only' and audio_sentiment_info:
                sentiment_section += f"\n*Note: Only audio analysis available (Prosodic Features)*\n"
                prosodic_features = audio_sentiment_info.get('prosodic_features', {})
                if prosodic_features:
                    energy = prosodic_features.get('energy', 0.0)
                    pitch = prosodic_features.get('pitch', 0.0)
                    tempo = prosodic_features.get('tempo', 0.0)
                    speech_ratio = prosodic_features.get('speech_ratio', 0.0)
                    sentiment_section += f"\n**Prosodic Features:**\n"
                    sentiment_section += f"- Energy: {energy:.4f}\n"
                    sentiment_section += f"- Pitch: {pitch:.2f} Hz\n"
                    sentiment_section += f"- Tempo: {tempo:.2f} words/sec\n"
                    sentiment_section += f"- Speech Ratio: {speech_ratio:.2%}\n"
        else:
            sentiment_section = "*No sentiment analysis available*"
        
        # Preparar sección de clasificación de LLM (Ollama o vLLM) si está disponible
        ollama_classification_section = ""
        if ollama_classification_result:
            ollama_label = ollama_classification_result.get('label', 'unknown')
            ollama_confidence = ollama_classification_result.get('confidence', 'Unknown')
            ollama_reasoning = ollama_classification_result.get('reasoning', 'No reasoning provided')
            ollama_original_label = ollama_classification_result.get('original_label', ollama_label)
            
            # Detectar si viene de vLLM o Ollama basándose en model_type
            model_type = ollama_classification_result.get('model_type', 'ollama_llm')
            if model_type == 'vllm_llm':
                llm_name = "vLLM"
                llm_source = "recommendations_vllm.py"
            else:
                llm_name = "Ollama"
                llm_source = "recommendations.py"
            
            ollama_classification_section = f"""

---

## Classification ({llm_name} LLM) - For Comparison

*Source: {llm_name} LLM ({llm_source})*  
*This classification is generated by the LLM for comparison with zero-shot classification above.*

**Classification Result:**
- **Category**: {ollama_label}
- **Confidence**: {ollama_confidence}
- **Original Label**: {ollama_original_label}
- **Reasoning**: {ollama_reasoning}

**Comparison:**
- **Zero-shot (BART-MNLI)**: {classification_label} (score: {classification_score:.4f}, confidence: {classification_confidence})
- **{llm_name} LLM**: {ollama_label} (confidence: {ollama_confidence})

---
"""
        else:
            ollama_classification_section = ""
        
        markdown_content = f"""# Meeting Transcription and Analysis

## Metadata

- **Audio File**: `{filename}`
- **Audio Path**: `{audio_path}`
- **Processed At**: {processed_at}
- **Timestamp**: {timestamp}
{diarization_section}## Classification

*Source: {classification_model_type} (classify_transcription.py)*

{classification_summary}

**Full Classification Details:**
- **Category**: {classification_label}
- **Confidence Level**: {classification_confidence}
- **Score**: {classification_score:.4f} ({classification_score:.2%})
- **Description**: {classification_description}

**All Category Scores:**
{chr(10).join([f"- {label}: {score:.4f} ({score:.2%})" for label, score in sorted(classification_result.get('all_scores', {}).items(), key=lambda x: x[1], reverse=True)])}
{ollama_classification_section}

## Sentiment Analysis

*Source: Hybrid (Text: FinBERT + Audio: Prosodic Features)*

{sentiment_section}

---

## Transcription

*Source: Whisper (speech.py)*  
*Length: {transcription_length} characters*

{transcription}
"""
        
        # Si hay transcripción alineada con diarización, añadir sección adicional
        if aligned_transcription:
            diarized_section = "\n\n## Transcription by Speaker\n\n"
            by_speaker = {}
            
            # Manejar tanto lista como dict (compatibilidad)
            if isinstance(aligned_transcription, list):
                # aligned_transcription es una lista de segmentos
                segments_to_process = aligned_transcription
            elif isinstance(aligned_transcription, dict):
                # Formato antiguo (dict) - extraer segmentos
                print("[SAVE] WARNING: aligned_transcription is a dict (old format), extracting segments...")
                segments_to_process = aligned_transcription.get('segments', [])
                if not isinstance(segments_to_process, list):
                    segments_to_process = []
            else:
                segments_to_process = []
            
            # Agrupar segmentos por hablante
            for segment in segments_to_process:
                if isinstance(segment, dict):
                    speaker = segment.get('speaker', 'UNKNOWN')
                    seg_text = segment.get('text', '')
                    if speaker not in by_speaker:
                        by_speaker[speaker] = []
                    if seg_text:
                        by_speaker[speaker].append(seg_text)
            
            # Generar sección por hablante
            if by_speaker:
                for speaker in sorted(by_speaker.keys()):
                    speaker_text = " ".join(by_speaker[speaker])
                    word_count = len(speaker_text.split())
                    diarized_section += f"### {speaker} ({word_count} words)\n\n"
                    diarized_section += f"{speaker_text}\n\n"
                
                markdown_content += diarized_section
        
        # Si hay entidades extraídas, añadir sección adicional
        if entities_result:
            try:
                # Intentar importar format_entities_summary usando importlib
                import importlib.util
                _module_dir = os.path.dirname(os.path.abspath(__file__))
                extract_entities_file = os.path.join(_module_dir, 'extract_entities.py')
                
                if os.path.exists(extract_entities_file):
                    spec = importlib.util.spec_from_file_location("extract_entities", extract_entities_file)
                    if spec and spec.loader:
                        extract_entities_module = importlib.util.module_from_spec(spec)
                        spec.loader.exec_module(extract_entities_module)
                        format_entities_summary = extract_entities_module.format_entities_summary
                        entities_section = "\n\n---\n\n"
                        entities_section += format_entities_summary(entities_result)
                        markdown_content += entities_section
                    else:
                        print("[SAVE] WARNING: Could not load extract_entities module for formatting")
                else:
                    print(f"[SAVE] WARNING: extract_entities.py not found at {extract_entities_file}")
            except Exception as e:
                print(f"[SAVE] WARNING: Error formatting entities summary: {e}")
                # Continuar sin la sección de entidades
        
        # Asegurar que summary, recommendations y priority_items sean strings
        if summary is None:
            summary = "[No summary generated]"
        if recommendations is None:
            recommendations = "[No recommendations generated]"
        if priority_items is None:
            priority_items = "[No priority items generated]"
        
        if not isinstance(summary, str):
            summary = str(summary)
        if not isinstance(recommendations, str):
            recommendations = str(recommendations)
        if not isinstance(priority_items, str):
            priority_items = str(priority_items)
        
        markdown_content += f"""
---

## Summary

*Source: Ollama (summary.py)*  
*Length: {len(summary)} characters*

{summary}

---

## Recommendations

*Source: Ollama (recommendations.py)*  
*Length: {len(recommendations)} characters*

{recommendations}

---

## Priority Items

*Source: Ollama (recommendations.py)*  
*Length: {len(priority_items)} characters*

{priority_items}

---

*Generated automatically by the meetings processing system*
"""
        
        # Guardar en formato Markdown
        print(f"[SAVE] Writing to file: {output_path}")
        print(f"[SAVE] Markdown content length: {len(markdown_content)} characters")
        
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(markdown_content)
        
        # Verificar que el archivo se creó y contiene el contenido completo
        if output_path.exists():
            file_size = output_path.stat().st_size
            print(f"[SAVE] Results saved successfully to: {output_path}")
            print(f"[SAVE] File size: {file_size} bytes")
            
            # Verificar que el archivo contiene la transcripción completa
            with open(output_path, 'r', encoding='utf-8') as f:
                saved_content = f.read()
                if transcription in saved_content:
                    print(f"[SAVE] VERIFIED: Full transcription is present in saved file")
                else:
                    print(f"[SAVE] WARNING: Transcription might be missing or truncated in saved file")
                    # Verificar al menos el inicio y fin
                    if transcription[:100] in saved_content:
                        print(f"[SAVE] First 100 chars of transcription found in file")
                    if transcription[-100:] in saved_content:
                        print(f"[SAVE] Last 100 chars of transcription found in file")
        else:
            print(f"[SAVE] ERROR: File was not created at: {output_path}")
        
        return output_path
    except Exception as e:
        print(f"[SAVE] ERROR in save_results_to_disk: {e}")
        import traceback
        traceback.print_exc()
        raise

    #return {'summary': minutes_of_meeting, 'audio_path': audio_path, 'audio_filename': filename}
