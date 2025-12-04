"""
MCP Server para ConnectAPI
Proporciona una interfaz MCP (Model Context Protocol) para todos los métodos del API
"""

import json
import asyncio
from typing import Any, Dict, List, Optional
from datetime import datetime, timedelta

from .client import ConnectAPIClient, load_config


class ConnectAPIMCPServer:
    """Servidor MCP para exponer los métodos de ConnectAPI"""
    
    def __init__(self, config_path: Optional[str] = None):
        """
        Inicializa el servidor MCP
        
        Args:
            config_path: Ruta al archivo de configuración
        """
        self.client = ConnectAPIClient(config_path=config_path)
    
    async def get_tools(self) -> List[Dict[str, Any]]:
        """
        Retorna la lista de herramientas disponibles en el servidor MCP
        
        Returns:
            List[Dict]: Lista de herramientas disponibles
        """
        return [
            {
                "name": "get_calls",
                "description": "Obtiene una lista de llamadas con filtros opcionales de fecha",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "start_date": {
                            "type": "string",
                            "format": "date-time",
                            "description": "Fecha de inicio (ISO 8601). Si no se proporciona, usa el día anterior"
                        },
                        "end_date": {
                            "type": "string",
                            "format": "date-time",
                            "description": "Fecha de fin (ISO 8601). Si no se proporciona, usa el fin del día anterior"
                        },
                        "limit": {
                            "type": "integer",
                            "description": "Número máximo de resultados"
                        },
                        "offset": {
                            "type": "integer",
                            "description": "Offset para paginación"
                        }
                    }
                }
            },
            {
                "name": "get_calls_yesterday",
                "description": "Obtiene todas las llamadas del día anterior",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "limit": {
                            "type": "integer",
                            "description": "Número máximo de resultados"
                        }
                    }
                }
            },
            {
                "name": "get_call_by_id",
                "description": "Obtiene los detalles de una llamada específica por su ID",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "call_id": {
                            "type": "string",
                            "description": "ID de la llamada"
                        }
                    },
                    "required": ["call_id"]
                }
            },
            {
                "name": "get_call_transcript",
                "description": "Obtiene la transcripción de texto de una llamada",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "call_id": {
                            "type": "string",
                            "description": "ID de la llamada"
                        }
                    },
                    "required": ["call_id"]
                }
            },
            {
                "name": "get_call_recording",
                "description": "Obtiene la URL o información de la grabación de audio de una llamada",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "call_id": {
                            "type": "string",
                            "description": "ID de la llamada"
                        },
                        "format": {
                            "type": "string",
                            "description": "Formato del audio (mp3, wav, etc.)",
                            "default": "mp3"
                        }
                    },
                    "required": ["call_id"]
                }
            },
            {
                "name": "download_call_recording",
                "description": "Descarga la grabación de audio de una llamada a un archivo local",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "call_id": {
                            "type": "string",
                            "description": "ID de la llamada"
                        },
                        "output_path": {
                            "type": "string",
                            "description": "Ruta donde guardar el archivo"
                        },
                        "format": {
                            "type": "string",
                            "description": "Formato del audio",
                            "default": "mp3"
                        }
                    },
                    "required": ["call_id", "output_path"]
                }
            },
            {
                "name": "get_interactions",
                "description": "Obtiene una lista de interacciones (llamadas, chats, emails, etc.)",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "start_date": {
                            "type": "string",
                            "format": "date-time",
                            "description": "Fecha de inicio"
                        },
                        "end_date": {
                            "type": "string",
                            "format": "date-time",
                            "description": "Fecha de fin"
                        },
                        "limit": {
                            "type": "integer",
                            "description": "Número máximo de resultados"
                        }
                    }
                }
            },
            {
                "name": "search_calls",
                "description": "Busca llamadas por texto en transcripciones",
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "Texto a buscar"
                        },
                        "start_date": {
                            "type": "string",
                            "format": "date-time",
                            "description": "Fecha de inicio"
                        },
                        "end_date": {
                            "type": "string",
                            "format": "date-time",
                            "description": "Fecha de fin"
                        }
                    },
                    "required": ["query"]
                }
            }
        ]
    
    async def call_tool(self, name: str, arguments: Dict[str, Any]) -> Dict[str, Any]:
        """
        Ejecuta una herramienta del servidor MCP
        
        Args:
            name: Nombre de la herramienta
            arguments: Argumentos para la herramienta
            
        Returns:
            Dict: Resultado de la ejecución de la herramienta
        """
        try:
            if name == "get_calls":
                start_date = None
                end_date = None
                
                if "start_date" in arguments:
                    start_date = datetime.fromisoformat(arguments["start_date"].replace('Z', '+00:00'))
                if "end_date" in arguments:
                    end_date = datetime.fromisoformat(arguments["end_date"].replace('Z', '+00:00'))
                
                result = self.client.get_calls(
                    start_date=start_date,
                    end_date=end_date,
                    limit=arguments.get("limit"),
                    offset=arguments.get("offset")
                )
                return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}
            
            elif name == "get_calls_yesterday":
                result = self.client.get_calls_yesterday(limit=arguments.get("limit"))
                return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}
            
            elif name == "get_call_by_id":
                result = self.client.get_call_by_id(arguments["call_id"])
                return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}
            
            elif name == "get_call_transcript":
                result = self.client.get_call_transcript(arguments["call_id"])
                return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}
            
            elif name == "get_call_recording":
                # Para MCP, retornamos información sobre la grabación en lugar de los bytes
                call_id = arguments["call_id"]
                format = arguments.get("format", "mp3")
                result = {
                    "call_id": call_id,
                    "format": format,
                    "message": "Use download_call_recording para descargar el archivo",
                    "endpoint": f"calls/{call_id}/recording?format={format}"
                }
                return {"content": [{"type": "text", "text": json.dumps(result, indent=2)}]}
            
            elif name == "download_call_recording":
                output_path = self.client.download_call_recording(
                    arguments["call_id"],
                    arguments["output_path"],
                    arguments.get("format", "mp3")
                )
                result = {
                    "success": True,
                    "call_id": arguments["call_id"],
                    "output_path": output_path,
                    "message": f"Grabación descargada exitosamente a {output_path}"
                }
                return {"content": [{"type": "text", "text": json.dumps(result, indent=2)}]}
            
            elif name == "get_interactions":
                start_date = None
                end_date = None
                
                if "start_date" in arguments:
                    start_date = datetime.fromisoformat(arguments["start_date"].replace('Z', '+00:00'))
                if "end_date" in arguments:
                    end_date = datetime.fromisoformat(arguments["end_date"].replace('Z', '+00:00'))
                
                result = self.client.get_interactions(
                    start_date=start_date,
                    end_date=end_date,
                    limit=arguments.get("limit")
                )
                return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}
            
            elif name == "search_calls":
                start_date = None
                end_date = None
                
                if "start_date" in arguments:
                    start_date = datetime.fromisoformat(arguments["start_date"].replace('Z', '+00:00'))
                if "end_date" in arguments:
                    end_date = datetime.fromisoformat(arguments["end_date"].replace('Z', '+00:00'))
                
                result = self.client.search_calls(
                    arguments["query"],
                    start_date=start_date,
                    end_date=end_date
                )
                return {"content": [{"type": "text", "text": json.dumps(result, indent=2, default=str)}]}
            
            else:
                return {
                    "isError": True,
                    "content": [{"type": "text", "text": f"Herramienta desconocida: {name}"}]
                }
        
        except Exception as e:
            return {
                "isError": True,
                "content": [{"type": "text", "text": f"Error ejecutando {name}: {str(e)}"}]
            }


# Función helper para crear una instancia del servidor MCP
def create_mcp_server(config_path: Optional[str] = None) -> ConnectAPIMCPServer:
    """
    Crea una instancia del servidor MCP
    
    Args:
        config_path: Ruta al archivo de configuración
        
    Returns:
        ConnectAPIMCPServer: Instancia del servidor
    """
    return ConnectAPIMCPServer(config_path=config_path)



