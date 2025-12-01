source ./venv/bin/activate
nohup celery -A app.celery worker --loglevel=info -f celery.logs &
nohup pyhton3.11 ./app.py &
