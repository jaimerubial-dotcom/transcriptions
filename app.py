import os
from flask import Flask, render_template, request, redirect, jsonify, send_from_directory
from flask_cors import CORS
from markdown import markdown
import re

from werkzeug.utils import secure_filename

from celery import Celery

from utils import convert_to_wav

from global_variables import BASE_DATA_UPLOADED_RECORDINGS_DIRECTORY
from speech import get_speech_transcription
from summary import get_minutes_of_meeting
from config import get_config


def make_celery(app):
    """Crea instancia de Celery usando configuración desde config.json"""
    import os
    
    # Limpiar variables de entorno que puedan sobrescribir la configuración
    # Celery puede leer CELERY_BROKER_URL de las variables de entorno
    env_vars_to_remove = ['CELERY_BROKER_URL', 'BROKER_URL', 'CELERY_BROKER']
    for env_var in env_vars_to_remove:
        if env_var in os.environ:
            print(f"[DEBUG] Removiendo variable de entorno {env_var} que podria sobrescribir configuracion")
            del os.environ[env_var]
    
    config = get_config()
    broker_url = config.rabbitmq_broker_url
    
    # Crear instancia de Celery sin broker inicialmente para evitar valores por defecto
    celery = Celery(app.import_name)
    
    # Configurar broker y backend explícitamente ANTES de cualquier otra configuración
    celery.conf.broker_url = broker_url
    celery.conf.result_backend = config.redis_backend_url
    
    # Actualizar configuración completa
    celery.conf.update(app.config)
    celery.conf.update(
        broker_url=broker_url,
        broker=broker_url,  # También establecer broker directamente
        result_backend=config.redis_backend_url,
        broker_connection_retry_on_startup=True,
        broker_connection_retry=True,
        broker_connection_max_retries=10
    )
    
    # Forzar que use la URL configurada (no valores por defecto)
    celery.set_default()
    class ContextTask(celery.Task):
        def __call__(self, *args, **kwargs):
            with app.app_context():
                return self.run(*args, **kwargs)
    celery.Task = ContextTask
    return celery

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = BASE_DATA_UPLOADED_RECORDINGS_DIRECTORY
app.config['ALLOWED_EXTENSIONS'] = {'mp4', 'wav', 'mp3'}
CORS(app)
celery = make_celery(app)

from tasks import process_audio

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in app.config['ALLOWED_EXTENSIONS']

@app.route('/check_task/<task_id>')
def check_task(task_id):
    task = process_audio.AsyncResult(task_id)
    response = {
        'status': task.state,
        'info': task.info.get('info', 'COMPLETED'),
        'filename': task.info.get('audio_filename', '')
    }
    return jsonify(response)

@app.route('/audio/<filename>')
def send_audio(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

@app.route('/results/<task_id>')
def results(task_id):
    task = process_audio.AsyncResult(task_id)
    if task.state == 'SUCCESS':
        result = task.result
        file_type = 'video' if result['audio_filename'].endswith(('.mp4', '.mov', '.avi')) else 'audio'
        
        # Process markdown for all text fields
        minutes_of_meeting_html = markdown(clean_markdown(result['summary']), extensions=['extra', 'toc', 'tables', 'fenced_code', 'codehilite'])
        recommendations_html = markdown(clean_markdown(result.get('recommendations', '')), extensions=['extra', 'toc', 'tables', 'fenced_code', 'codehilite'])
        priority_items_html = markdown(clean_markdown(result.get('priority_items', '')), extensions=['extra', 'toc', 'tables', 'fenced_code', 'codehilite'])
        
        return render_template('result.html',
                             minutes_of_meeting=minutes_of_meeting_html,
                             recommendations=recommendations_html,
                             priority_items=priority_items_html,
                             recording_status="Completed",
                             recording_filename=result['audio_filename'],
                             audio_path=os.path.join('/audio', result['audio_filename']),
                             file_type=file_type)
    else:
        return render_template('result.html',
                             minutes_of_meeting='Processing...',
                             recommendations='',
                             priority_items='',
                             recording_status="Unknown",
                             recording_filename='',
                             audio_path=os.path.join('/audio', "#"))

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/upload', methods=['POST'])
def upload_file():
    if 'file' not in request.files:
        return redirect(request.url)
    
    file = request.files['file']
    if file.filename == '' or not allowed_file(file.filename):
        return redirect(request.url)
    
    filename = secure_filename(file.filename)
    print(filename)
    file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(file_path)
    print(file_path)
    
    audio_path = convert_to_wav(file_path)

    print("Audio Path: "+audio_path)
    print("Filename: "+filename)
    
    task = process_audio.delay(audio_path, filename)

    return jsonify({'task_id': task.id})

def clean_markdown(text):
    """
    Clean and improve markdown text generated by Ollama
    """
    if not text:
        return ""
    
    # Replace * with - for bullet points
    text = re.sub(r'^\s*\*\s+', '- ', text, flags=re.MULTILINE)
    
    # Replace + with - for sub-bullet points (add indentation)
    text = re.sub(r'^\s*\+\s+', '  - ', text, flags=re.MULTILINE)
    
    # Ensure proper spacing around headers
    text = re.sub(r'^([#]+)([^#\s])', r'\1 \2', text, flags=re.MULTILINE)
    
    # Fix multiple newlines
    text = re.sub(r'\n{3,}', '\n\n', text)
    
    # Ensure proper list formatting
    text = re.sub(r'^\s*-\s*$', '', text, flags=re.MULTILINE)  # Remove empty list items
    
    return text.strip()

if __name__ == '__main__':
    config = get_config()
    app.run(
        debug=config.flask_debug,
        port=config.flask_port,
        host=config.flask_host
    )
