"""
Script para fine-tuning de FinBERT con nuestras categorías bancarias específicas.

Este script entrena FinBERT para clasificar transcripciones en las 10 categorías
bancarias definidas en config.json.

Uso:
    python finetune_finbert.py --data_dir data/training_data --output_dir models/finbert-finetuned

Requisitos:
    - Dataset en formato JSON o CSV con columnas: 'text' y 'label'
    - Al menos 50-100 ejemplos por categoría (recomendado: 100+)
    - GPU con al menos 8GB de VRAM (recomendado: 16GB+)
"""

import argparse
import json
import os
from pathlib import Path
import torch
from torch.utils.data import Dataset, DataLoader
from transformers import (
    AutoTokenizer,
    AutoModelForSequenceClassification,
    TrainingArguments,
    Trainer,
    EarlyStoppingCallback
)
from sklearn.metrics import accuracy_score, precision_recall_fscore_support, confusion_matrix
import numpy as np
from config import get_config
import sys


class BankingDataset(Dataset):
    """Dataset para clasificación bancaria"""
    
    def __init__(self, texts, labels, tokenizer, max_length=512):
        self.texts = texts
        self.labels = labels
        self.tokenizer = tokenizer
        self.max_length = max_length
    
    def __len__(self):
        return len(self.texts)
    
    def __getitem__(self, idx):
        text = str(self.texts[idx])
        label = self.labels[idx]
        
        encoding = self.tokenizer(
            text,
            truncation=True,
            padding='max_length',
            max_length=self.max_length,
            return_tensors='pt'
        )
        
        return {
            'input_ids': encoding['input_ids'].flatten(),
            'attention_mask': encoding['attention_mask'].flatten(),
            'labels': torch.tensor(label, dtype=torch.long)
        }


def load_dataset(data_path, label_to_id):
    """Carga dataset desde JSON o CSV"""
    data_path = Path(data_path)
    
    if data_path.suffix == '.json':
        with open(data_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    elif data_path.suffix == '.csv':
        import pandas as pd
        data = pd.read_csv(data_path)
        data = data.to_dict('records')
    else:
        raise ValueError(f"Formato no soportado: {data_path.suffix}")
    
    texts = []
    labels = []
    
    for item in data:
        text = item.get('text', item.get('transcription', ''))
        label = item.get('label', item.get('category', ''))
        
        if not text or not label:
            continue
        
        if label not in label_to_id:
            print(f"[WARNING] Label '{label}' no encontrada en categorías, saltando...")
            continue
        
        texts.append(text)
        labels.append(label_to_id[label])
    
    return texts, labels


def compute_metrics(eval_pred):
    """Calcula métricas de evaluación"""
    predictions, labels = eval_pred
    predictions = np.argmax(predictions, axis=1)
    
    accuracy = accuracy_score(labels, predictions)
    precision, recall, f1, _ = precision_recall_fscore_support(
        labels, predictions, average='weighted', zero_division=0
    )
    
    return {
        'accuracy': accuracy,
        'precision': precision,
        'recall': recall,
        'f1': f1
    }


def main():
    parser = argparse.ArgumentParser(description='Fine-tune FinBERT para clasificación bancaria')
    parser.add_argument('--data_dir', type=str, required=True,
                        help='Directorio con datos de entrenamiento (JSON o CSV)')
    parser.add_argument('--output_dir', type=str, default='models/finbert-finetuned',
                        help='Directorio de salida para el modelo fine-tuneado')
    parser.add_argument('--base_model', type=str, default='ProsusAI/finbert',
                        help='Modelo base de FinBERT')
    parser.add_argument('--epochs', type=int, default=5,
                        help='Número de épocas de entrenamiento')
    parser.add_argument('--batch_size', type=int, default=16,
                        help='Tamaño de batch')
    parser.add_argument('--learning_rate', type=float, default=2e-5,
                        help='Learning rate')
    parser.add_argument('--max_length', type=int, default=512,
                        help='Longitud máxima de secuencia')
    parser.add_argument('--train_split', type=float, default=0.8,
                        help='Proporción de datos para entrenamiento (resto para validación)')
    parser.add_argument('--use_gpu', action='store_true', default=True,
                        help='Usar GPU si está disponible')
    
    args = parser.parse_args()
    
    # Obtener configuración
    config = get_config()
    labels = config.classification_labels
    label_to_id = {label: idx for idx, label in enumerate(labels)}
    id_to_label = {idx: label for label, idx in label_to_id.items()}
    num_labels = len(labels)
    
    print(f"[FINETUNE] Configuración:")
    print(f"  Modelo base: {args.base_model}")
    print(f"  Categorías: {num_labels}")
    print(f"  Labels: {labels}")
    print(f"  Épocas: {args.epochs}")
    print(f"  Batch size: {args.batch_size}")
    print(f"  Learning rate: {args.learning_rate}")
    sys.stdout.flush()
    
    # Cargar datos
    data_path = Path(args.data_dir)
    if data_path.is_file():
        # Un solo archivo
        print(f"[FINETUNE] Cargando datos de: {data_path}")
        texts, labels = load_dataset(data_path, label_to_id)
    elif data_path.is_dir():
        # Directorio con múltiples archivos
        json_files = list(data_path.glob('*.json'))
        csv_files = list(data_path.glob('*.csv'))
        all_files = json_files + csv_files
        
        if not all_files:
            raise ValueError(f"No se encontraron archivos JSON o CSV en {data_path}")
        
        texts = []
        labels = []
        for file_path in all_files:
            print(f"[FINETUNE] Cargando datos de: {file_path}")
            t, l = load_dataset(file_path, label_to_id)
            texts.extend(t)
            labels.extend(l)
    else:
        raise ValueError(f"Ruta de datos no válida: {data_path}")
    
    print(f"[FINETUNE] Total de ejemplos cargados: {len(texts)}")
    sys.stdout.flush()
    
    # Dividir en train/val
    split_idx = int(len(texts) * args.train_split)
    train_texts = texts[:split_idx]
    train_labels = labels[:split_idx]
    val_texts = texts[split_idx:]
    val_labels = labels[split_idx:]
    
    print(f"[FINETUNE] Train: {len(train_texts)} ejemplos")
    print(f"[FINETUNE] Validation: {len(val_texts)} ejemplos")
    sys.stdout.flush()
    
    # Cargar tokenizer y modelo
    print(f"[FINETUNE] Cargando modelo base: {args.base_model}")
    sys.stdout.flush()
    
    tokenizer = AutoTokenizer.from_pretrained(args.base_model)
    model = AutoModelForSequenceClassification.from_pretrained(
        args.base_model,
        num_labels=num_labels,
        problem_type="single_label_classification"
    )
    
    # Crear datasets
    train_dataset = BankingDataset(train_texts, train_labels, tokenizer, args.max_length)
    val_dataset = BankingDataset(val_texts, val_labels, tokenizer, args.max_length)
    
    # Configurar entrenamiento
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    training_args = TrainingArguments(
        output_dir=str(output_dir),
        num_train_epochs=args.epochs,
        per_device_train_batch_size=args.batch_size,
        per_device_eval_batch_size=args.batch_size,
        learning_rate=args.learning_rate,
        weight_decay=0.01,
        logging_dir=str(output_dir / 'logs'),
        logging_steps=10,
        eval_strategy="epoch",
        save_strategy="epoch",
        load_best_model_at_end=True,
        metric_for_best_model="f1",
        greater_is_better=True,
        save_total_limit=3,
        fp16=torch.cuda.is_available() and args.use_gpu,
        dataloader_pin_memory=True,
        report_to="none"  # No usar wandb/tensorboard por defecto
    )
    
    # Crear trainer
    trainer = Trainer(
        model=model,
        args=training_args,
        train_dataset=train_dataset,
        eval_dataset=val_dataset,
        compute_metrics=compute_metrics,
        callbacks=[EarlyStoppingCallback(early_stopping_patience=3)]
    )
    
    # Entrenar
    print(f"[FINETUNE] Iniciando entrenamiento...")
    sys.stdout.flush()
    
    trainer.train()
    
    # Guardar modelo final
    print(f"[FINETUNE] Guardando modelo en: {output_dir}")
    sys.stdout.flush()
    
    trainer.save_model(str(output_dir))
    tokenizer.save_pretrained(str(output_dir))
    
    # Guardar mapeo de labels
    label_mapping = {
        'id_to_label': id_to_label,
        'label_to_id': label_to_id,
        'labels': labels
    }
    with open(output_dir / 'label_mapping.json', 'w', encoding='utf-8') as f:
        json.dump(label_mapping, f, indent=2, ensure_ascii=False)
    
    # Evaluación final
    print(f"[FINETUNE] Evaluando modelo final...")
    sys.stdout.flush()
    
    eval_results = trainer.evaluate()
    print(f"[FINETUNE] Resultados finales:")
    for key, value in eval_results.items():
        print(f"  {key}: {value:.4f}")
    sys.stdout.flush()
    
    print(f"[FINETUNE] Fine-tuning completado!")
    print(f"[FINETUNE] Modelo guardado en: {output_dir}")
    print(f"[FINETUNE] Para usar este modelo, actualiza config.json:")
    print(f"  'models.classification.method': 'finbert'")
    print(f"  'models.classification.finbert.model_path': '{output_dir}'")
    sys.stdout.flush()


if __name__ == '__main__':
    main()




