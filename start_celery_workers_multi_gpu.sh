#!/bin/bash
# Script para iniciar múltiples workers de Celery, uno por GPU
# Uso: ./start_celery_workers_multi_gpu.sh [opciones]

# Detectar número de GPUs
NUM_GPUS=$(python -c "import torch; print(torch.cuda.device_count() if torch.cuda.is_available() else 0)" 2>/dev/null || echo "0")

if [ "$NUM_GPUS" -eq "0" ]; then
    echo "[WARNING] No GPUs detected. Starting single CPU worker."
    NUM_GPUS=1
    USE_GPU=false
else
    echo "[INFO] Detected $NUM_GPUS GPU(s)"
    USE_GPU=true
fi

# Configuración por defecto
CONCURRENCY=${CONCURRENCY:-1}
LOGLEVEL=${LOGLEVEL:-info}
DETACH=${DETACH:-false}

# Parsear argumentos
while [[ $# -gt 0 ]]; do
    case $1 in
        --workers)
            NUM_GPUS="$2"
            shift 2
            ;;
        --concurrency)
            CONCURRENCY="$2"
            shift 2
            ;;
        --loglevel)
            LOGLEVEL="$2"
            shift 2
            ;;
        --detach)
            DETACH=true
            shift
            ;;
        --help)
            echo "Usage: $0 [options]"
            echo "Options:"
            echo "  --workers N      Number of workers (default: number of GPUs)"
            echo "  --concurrency N  Concurrency per worker (default: 1)"
            echo "  --loglevel LEVEL Log level (default: info)"
            echo "  --detach         Run workers in background"
            exit 0
            ;;
        *)
            echo "Unknown option: $1"
            exit 1
            ;;
    esac
done

echo "============================================================"
echo "CELERY MULTI-GPU WORKER STARTER"
echo "============================================================"
echo ""
echo "Workers to start: $NUM_GPUS"
echo "Concurrency per worker: $CONCURRENCY"
echo "Log level: $LOGLEVEL"
echo "Detached mode: $DETACH"
echo ""

# Crear directorio para logs si no existe
mkdir -p logs

# Iniciar workers
if [ "$DETACH" = true ]; then
    echo "[INFO] Starting workers in background mode..."
    for i in $(seq 0 $((NUM_GPUS - 1))); do
        if [ "$USE_GPU" = true ]; then
            GPU_ID=$i
            echo "[INFO] Starting worker for GPU $GPU_ID..."
            CUDA_VISIBLE_DEVICES=$GPU_ID celery -A tasks worker \
                --loglevel=$LOGLEVEL \
                --concurrency=$CONCURRENCY \
                --hostname=worker-gpu${GPU_ID}@%h \
                > logs/celery_worker_gpu${GPU_ID}.log 2>&1 &
            echo "       Worker started (PID: $!, GPU: $GPU_ID)"
        else
            echo "[INFO] Starting CPU worker..."
            celery -A tasks worker \
                --loglevel=$LOGLEVEL \
                --concurrency=$CONCURRENCY \
                --hostname=worker-cpu@%h \
                > logs/celery_worker_cpu.log 2>&1 &
            echo "       Worker started (PID: $!)"
        fi
        sleep 2
    done
    
    echo ""
    echo "============================================================"
    echo "WORKERS STARTED"
    echo "============================================================"
    echo "Workers are running in background."
    echo "Check logs in: logs/celery_worker_gpu*.log"
    echo ""
    echo "To stop workers, use:"
    echo "  python stop_celery_workers.py"
    echo "  or"
    echo "  celery -A tasks control shutdown"
else
    echo "[INFO] Starting workers in foreground mode..."
    echo "[WARNING] In foreground mode, only one worker can run at a time."
    echo "[INFO] For multiple workers, use --detach or start manually:"
    echo ""
    for i in $(seq 0 $((NUM_GPUS - 1))); do
        if [ "$USE_GPU" = true ]; then
            echo "  Terminal $((i + 1)): CUDA_VISIBLE_DEVICES=$i celery -A tasks worker --loglevel $LOGLEVEL --concurrency $CONCURRENCY --hostname=worker-gpu${i}@%h"
        else
            echo "  Terminal 1: celery -A tasks worker --loglevel $LOGLEVEL --concurrency $CONCURRENCY --hostname=worker-cpu@%h"
        fi
    done
    echo ""
    read -p "Start single worker in foreground anyway? (y/n): " response
    if [ "$response" != "y" ]; then
        exit 0
    fi
    
    if [ "$USE_GPU" = true ]; then
        CUDA_VISIBLE_DEVICES=0 celery -A tasks worker \
            --loglevel=$LOGLEVEL \
            --concurrency=$CONCURRENCY \
            --hostname=worker-gpu0@%h
    else
        celery -A tasks worker \
            --loglevel=$LOGLEVEL \
            --concurrency=$CONCURRENCY \
            --hostname=worker-cpu@%h
    fi
fi




