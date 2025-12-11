"""
Análisis riguroso de mensajes SWIFT MT566 (Corporate Action Notification).

Este script parsea, valida y documenta todos los campos de un mensaje MT566,
proporcionando un análisis completo y detallado.
"""

import requests
import re
from typing import Dict, List, Optional, Tuple
from datetime import datetime
import json

# URL de tu API Ollama local
OLLAMA_API_URL = "http://localhost:11434/v1/chat/completions"

# Especificación de campos MT566 (Corporate Action Notification)
MT566_FIELD_SPECS = {
    "20": {
        "name": "Reference",
        "format": "16x",
        "mandatory": False,
        "description": "Transaction reference number assigned by the sender (optional field)"
    },
    "20C": {
        "name": "Reference (with Qualifier)",
        "format": "4!c//16x",
        "mandatory": False,  # Obligatorio solo en Sequence A con qualifiers CORP o SEME
        "description": "Reference with qualifier. In Sequence A, qualifiers CORP (Corporate Action Reference) or SEME (Sender's Message Reference) are mandatory.",
        "qualifiers": {
            "CORP": "Corporate Action Reference (mandatory in Sequence A)",
            "SEME": "Sender's Message Reference (mandatory in Sequence A)",
            "PREV": "Previous Message Reference",
            "RELA": "Related Message Reference",
            "CACN": "Case Number",
            "COAF": "Official Corporate Action Event Reference",
            "MITI": "Market Infrastructure Transaction Identification",
            "TAVO": "Tax Voucher Reference",
            "PROC": "Processing Reference"
        },
        "note": "Field 20 (simple) is optional. Field 20C with qualifiers CORP or SEME is mandatory in Sequence A (General Information)."
    },
    "23G": {
        "name": "Function of the Message",
        "format": "4!a",
        "mandatory": True,
        "description": "Function code: NEWM (new message), CANC (cancellation), REPL (replacement), etc.",
        "values": {
            "NEWM": "New message",
            "CANC": "Cancellation",
            "REPL": "Replacement",
            "DUPL": "Duplicate"
        }
    },
    "22F": {
        "name": "Indicator",
        "format": "4!a[/35x]",
        "mandatory": False,
        "description": "Type of corporate action or indicator",
        "values": {
            "CAEV": "Corporate Action Event",
            "CAWU": "Cash Withdrawal",
            "DRAW": "Drawing",
            "REDM": "Redemption",
            "EXER": "Exercise",
            "ODLT": "Odd Lot Sale",
            "SPLI": "Split",
            "RHDI": "Rights Issue",
            "DVCA": "Dividend",
            "DVSE": "Dividend Election",
            "CHAN": "Change",
            "EXWA": "Exchange",
            "INCR": "Increase",
            "DECR": "Decrease",
            "CONV": "Conversion",
            "MERGE": "Merger",
            "SPIN": "Spin-off",
            "TEND": "Tender",
            "BONU": "Bonus",
            "RHDI": "Rights Issue",
            "EXOF": "Exchange Offer",
            "CAPG": "Capital Gains",
            "CAPI": "Capitalisation",
            "INTR": "Interest Payment",
            "LIQU": "Liquidation",
            "PRII": "Principal and Interest",
            "REDO": "Redemption at Option of Issuer",
            "REDM": "Redemption at Option of Holder",
            "REDP": "Partial Redemption",
            "REGR": "Regulatory",
            "SHPR": "Shares Premium",
            "SMAL": "Small Lots",
            "SOFF": "Shares Offer",
            "SPLF": "Split Final",
            "TAXR": "Tax Reclaim",
            "TEND": "Tender",
            "TREC": "Tax Reclaim",
            "WTRC": "Withholding Tax Relief Certification",
            "OTHR": "Other"
        }
    },
    "98A": {
        "name": "Date/Time",
        "format": "4!c//8!n",
        "mandatory": False,
        "description": "Date and time information",
        "subfields": {
            "STAT": "Status date",
            "PAYD": "Payment date",
            "EXPI": "Expiry date",
            "RDTE": "Record date",
            "EXCH": "Exchange date",
            "EARL": "Early deadline",
            "LATE": "Late deadline",
            "ADMT": "Admission date",
            "RDDT": "Record date",
            "REGI": "Registration date",
            "REQU": "Requested execution date",
            "SETT": "Settlement date",
            "TRAD": "Trade date",
            "VALU": "Valuation date"
        }
    },
    "98C": {
        "name": "Date/Time/Period",
        "format": "4!c//8!n[4!n][/[N]4!n[4!n]]",
        "mandatory": False,
        "description": "Date, time and period information"
    },
    "98E": {
        "name": "Date/Time/Period",
        "format": "4!c//8!n[4!n][/[N]4!n[4!n]]",
        "mandatory": False,
        "description": "Date, time and period information (extended format)"
    },
    "35B": {
        "name": "Identification of the Financial Instrument",
        "format": "[ISIN1!e12!c][4*35x]",
        "mandatory": False,
        "description": "ISIN and/or description of the financial instrument",
        "subfields": {
            "ISIN": "International Securities Identification Number"
        }
    },
    "36": {
        "name": "Quantity of Financial Instrument",
        "format": "4!d[15d]",
        "mandatory": False,
        "description": "Quantity of the financial instrument"
    },
    "19A": {
        "name": "Amount",
        "format": "4!c//[N]15d,3d",
        "mandatory": False,
        "description": "Amount in a specified currency",
        "subfields": {
            "NETT": "Net amount",
            "GROS": "Gross amount",
            "FAMT": "Final amount",
            "PAMT": "Provisional amount",
            "INTR": "Interest amount",
            "DIVI": "Dividend amount",
            "CAPG": "Capital gains amount",
            "TAXR": "Tax reclaim amount",
            "WHTX": "Withholding tax amount"
        }
    },
    "70E": {
        "name": "Narrative",
        "format": "6*35x",
        "mandatory": False,
        "description": "Additional narrative information"
    },
    "13A": {
        "name": "Number Identification",
        "format": "4!c//4!n/8!n",
        "mandatory": False,
        "description": "Number identification"
    },
    "25D": {
        "name": "Status",
        "format": "4!c[/4!c][/35x]",
        "mandatory": False,
        "description": "Status of the message or transaction"
    },
    "11A": {
        "name": "Currency",
        "format": "3!a",
        "mandatory": False,
        "description": "Currency code (ISO 4217)"
    },
    "92A": {
        "name": "Rate",
        "format": "4!c//[N]15d,3d",
        "mandatory": False,
        "description": "Rate information"
    },
    "90A": {
        "name": "Price",
        "format": "4!c//[N]15d,3d",
        "mandatory": False,
        "description": "Price information"
    },
    # Campos adicionales comunes en MT566
    "12A": {
        "name": "Type of Financial Instrument",
        "format": "4!c[/4!c][/35x]",
        "mandatory": False,
        "description": "Type of financial instrument"
    },
    "12B": {
        "name": "Type of Financial Instrument",
        "format": "4!c[/4!c][/35x]",
        "mandatory": False,
        "description": "Type of financial instrument (alternative format)"
    },
    "12C": {
        "name": "Type of Financial Instrument",
        "format": "4!c[/4!c][/35x]",
        "mandatory": False,
        "description": "Type of financial instrument (alternative format)"
    },
    "13B": {
        "name": "Number Identification",
        "format": "4!c//4!n/8!n",
        "mandatory": False,
        "description": "Number identification (alternative format)"
    },
    "16R": {
        "name": "Start of Block",
        "format": "16x",
        "mandatory": False,
        "description": "Start of a repeating block",
        "block_types": {
            "GENL": "General Information",
            "LINK": "Linkages",
            "USECU": "Underlying Securities",
            "FIA": "Financial Instrument Attributes",
            "CADET": "Corporate Action Details",
            "ADDINFO": "Additional Information",
            "CAOPT": "Corporate Action Options",
            "SECMOVE": "Securities Movement",
            "CASHMOVE": "Cash Movement",
            "TAX": "Tax Details",
            "FULL": "Full Details"
        }
    },
    "16S": {
        "name": "End of Block",
        "format": "16x",
        "mandatory": False,
        "description": "End of a repeating block"
    },
    "17B": {
        "name": "Type of Tax",
        "format": "4!c[/35x]",
        "mandatory": False,
        "description": "Type of tax applied"
    },
    "19B": {
        "name": "Amount",
        "format": "4!c//[N]15d,3d",
        "mandatory": False,
        "description": "Amount in a specified currency (alternative format)"
    },
    "25D": {
        "name": "Status",
        "format": "4!c[/4!c][/35x]",
        "mandatory": False,
        "description": "Status of the message or transaction",
        "values": {
            "ACPT": "Accepted",
            "RJCT": "Rejected",
            "PEND": "Pending",
            "REJT": "Rejected",
            "REMD": "Removed",
            "REPR": "Repaired"
        }
    },
    "36B": {
        "name": "Quantity of Financial Instrument",
        "format": "4!c//[N]15d,3d",
        "mandatory": False,
        "description": "Quantity of the financial instrument (with qualifier)"
    },
    "36D": {
        "name": "Quantity of Financial Instrument",
        "format": "4!c//[N]15d,3d",
        "mandatory": False,
        "description": "Quantity of the financial instrument (alternative format)"
    },
    "70C": {
        "name": "Narrative",
        "format": "6*35x",
        "mandatory": False,
        "description": "Additional narrative information (alternative format)"
    },
    "70D": {
        "name": "Narrative",
        "format": "6*35x",
        "mandatory": False,
        "description": "Additional narrative information (alternative format)"
    },
    "92B": {
        "name": "Rate",
        "format": "4!c//[N]15d,3d",
        "mandatory": False,
        "description": "Rate information (alternative format)"
    },
    "92C": {
        "name": "Rate",
        "format": "4!c//[N]15d,3d",
        "mandatory": False,
        "description": "Rate information (alternative format)"
    },
    "92D": {
        "name": "Rate",
        "format": "4!c//[N]15d,3d",
        "mandatory": False,
        "description": "Rate information (alternative format)"
    },
    "90B": {
        "name": "Price",
        "format": "4!c//[N]15d,3d",
        "mandatory": False,
        "description": "Price information (alternative format)"
    },
    "90C": {
        "name": "Price",
        "format": "4!c//[N]15d,3d",
        "mandatory": False,
        "description": "Price information (alternative format)"
    },
    "94B": {
        "name": "Place",
        "format": "4!c//[A-Z]{2,2}",
        "mandatory": False,
        "description": "Place of safekeeping or location",
        "subfields": {
            "PLIS": "Place of Listing",
            "REGI": "Place of Registration",
            "SAFE": "Place of Safekeeping",
            "TRAD": "Place of Trade"
        }
    },
    "94C": {
        "name": "Place",
        "format": "4!c//[A-Z]{2,2}",
        "mandatory": False,
        "description": "Place of safekeeping or location (alternative format)"
    },
    "94F": {
        "name": "Place",
        "format": "4!c//[A-Z]{2,2}",
        "mandatory": False,
        "description": "Place of safekeeping or location (alternative format)"
    },
    "95P": {
        "name": "Party",
        "format": "4!c//4!a2!a2!c[3!c]",
        "mandatory": False,
        "description": "Party identification (BIC format)",
        "subfields": {
            "ACOW": "Account Owner",
            "ACQR": "Acquirer",
            "AGNT": "Agent",
            "BUYR": "Buyer",
            "CASH": "Cash Party",
            "CLTR": "Central Securities Depository",
            "CONF": "Confirmation Party",
            "CTAC": "Contact Party",
            "DRAW": "Drawer",
            "EXCH": "Exchange",
            "ISSU": "Issuer",
            "LEGI": "Legal Entity Identifier",
            "PAYE": "Payee",
            "PAYR": "Payer",
            "REGI": "Registrar",
            "REGI": "Registrar",
            "REGT": "Registrar to the Register",
            "REPO": "Repo Seller",
            "REPU": "Repo Buyer",
            "SELL": "Seller",
            "TRAG": "Trade Agent",
            "TRCA": "Trade Confirmation Agent",
            "TRRE": "Trade Repository"
        }
    },
    "95Q": {
        "name": "Party",
        "format": "4!c//[A-Z]{2,2}",
        "mandatory": False,
        "description": "Party identification (alternative format)"
    },
    "95R": {
        "name": "Party",
        "format": "4!c//35x",
        "mandatory": False,
        "description": "Party identification (proprietary format)"
    },
    "97A": {
        "name": "Account",
        "format": "4!c//35x",
        "mandatory": False,
        "description": "Account identification",
        "subfields": {
            "SAFE": "Safekeeping Account",
            "CASH": "Cash Account",
            "SETT": "Settlement Account",
            "TRAD": "Trading Account"
        }
    },
    "97B": {
        "name": "Account",
        "format": "4!c//35x",
        "mandatory": False,
        "description": "Account identification (alternative format)"
    },
    "97C": {
        "name": "Account",
        "format": "4!c//35x",
        "mandatory": False,
        "description": "Account identification (alternative format)"
    },
    "97D": {
        "name": "Account",
        "format": "4!c//35x",
        "mandatory": False,
        "description": "Account identification (alternative format)"
    },
    "98B": {
        "name": "Date/Time/Period",
        "format": "4!c//8!n[4!n][/[N]4!n[4!n]]",
        "mandatory": False,
        "description": "Date, time and period information (alternative format)",
        "subfields": {
            "STAT": "Status date",
            "PAYD": "Payment date",
            "EXPI": "Expiry date",
            "RDTE": "Record date",
            "EXCH": "Exchange date",
            "EARL": "Early deadline",
            "LATE": "Late deadline",
            "ADMT": "Admission date",
            "RDDT": "Record date",
            "REGI": "Registration date",
            "REQU": "Requested execution date",
            "SETT": "Settlement date",
            "TRAD": "Trade date",
            "VALU": "Valuation date",
            "PREP": "Preparation date",
            "EXEC": "Execution date",
            "MATU": "Maturity date"
        }
    },
    "99A": {
        "name": "Number Count",
        "format": "4!c//[N]5!n",
        "mandatory": False,
        "description": "Number count"
    },
    "99B": {
        "name": "Number Count",
        "format": "4!c//[N]5!n",
        "mandatory": False,
        "description": "Number count (alternative format)"
    },
    # Campos adicionales comunes en MT566 (continuación)
    "17A": {
        "name": "Type of Tax",
        "format": "4!c[/35x]",
        "mandatory": False,
        "description": "Type of tax applied"
    },
    "17B": {
        "name": "Type of Tax",
        "format": "4!c[/35x]",
        "mandatory": False,
        "description": "Type of tax applied (alternative format)"
    },
    "19B": {
        "name": "Amount",
        "format": "4!c//[N]15d,3d",
        "mandatory": False,
        "description": "Amount in a specified currency (alternative format)"
    },
    "19C": {
        "name": "Amount",
        "format": "4!c//[N]15d,3d",
        "mandatory": False,
        "description": "Amount in a specified currency (alternative format)"
    },
    "93A": {
        "name": "Balance",
        "format": "4!c//[N]15d,3d",
        "mandatory": False,
        "description": "Balance information"
    },
    "93B": {
        "name": "Balance",
        "format": "4!c//[N]15d,3d",
        "mandatory": False,
        "description": "Balance information (alternative format)"
    },
    "93C": {
        "name": "Balance",
        "format": "4!c//[N]15d,3d",
        "mandatory": False,
        "description": "Balance information (alternative format)"
    },
    "93D": {
        "name": "Balance",
        "format": "4!c//[N]15d,3d",
        "mandatory": False,
        "description": "Balance information (alternative format)"
    },
    "94A": {
        "name": "Place",
        "format": "4!c//[A-Z]{2,2}",
        "mandatory": False,
        "description": "Place of safekeeping or location (alternative format)"
    },
    "94D": {
        "name": "Place",
        "format": "4!c//[A-Z]{2,2}",
        "mandatory": False,
        "description": "Place of safekeeping or location (alternative format)"
    },
    "94E": {
        "name": "Place",
        "format": "4!c//[A-Z]{2,2}",
        "mandatory": False,
        "description": "Place of safekeeping or location (alternative format)"
    },
    "95A": {
        "name": "Party",
        "format": "4!c//4!a2!a2!c[3!c]",
        "mandatory": False,
        "description": "Party identification (BIC format, alternative)"
    },
    "95C": {
        "name": "Party",
        "format": "4!c//35x",
        "mandatory": False,
        "description": "Party identification (proprietary format)"
    },
    "95S": {
        "name": "Party",
        "format": "4!c//35x",
        "mandatory": False,
        "description": "Party identification (alternative format)"
    },
    "96A": {
        "name": "Contact Details",
        "format": "4!c//35x",
        "mandatory": False,
        "description": "Contact details"
    },
    "96B": {
        "name": "Contact Details",
        "format": "4!c//35x",
        "mandatory": False,
        "description": "Contact details (alternative format)"
    },
    "96C": {
        "name": "Contact Details",
        "format": "4!c//35x",
        "mandatory": False,
        "description": "Contact details (alternative format)"
    },
    "97E": {
        "name": "Account",
        "format": "4!c//35x",
        "mandatory": False,
        "description": "Account identification (alternative format)"
    },
    "98D": {
        "name": "Date/Time/Period",
        "format": "4!c//8!n[4!n][/[N]4!n[4!n]]",
        "mandatory": False,
        "description": "Date, time and period information (alternative format)"
    },
    "99C": {
        "name": "Number Count",
        "format": "4!c//[N]5!n",
        "mandatory": False,
        "description": "Number count (alternative format)"
    }
}


def parse_swift_message(message: str) -> Dict:
    """
    Parsea un mensaje SWIFT completo y extrae todos los bloques y campos.
    
    Args:
        message: Mensaje SWIFT completo
        
    Returns:
        dict: Estructura parseada con bloques y campos
    """
    result = {
        "raw_message": message.strip(),
        "blocks": {},
        "fields": {},
        "errors": [],
        "warnings": []
    }
    
    # Parsear bloques SWIFT
    # Bloque 1: Basic Header Block {1:...}
    block1_match = re.search(r'\{1:([^}]+)\}', message)
    if block1_match:
        result["blocks"]["1"] = parse_block1(block1_match.group(1))
    else:
        result["errors"].append("Block 1 (Basic Header) not found")
    
    # Bloque 2: Application Header Block {2:...}
    block2_match = re.search(r'\{2:([^}]+)\}', message)
    if block2_match:
        result["blocks"]["2"] = parse_block2(block2_match.group(1))
    else:
        result["errors"].append("Block 2 (Application Header) not found")
    
    # Bloque 4: User Header Block {4:...}
    # Usar DOTALL para capturar contenido multilínea
    block4_match = re.search(r'\{4:(.*?)(?:-\}|$)', message, re.DOTALL)
    if block4_match:
        block4_content = block4_match.group(1).strip()
        parsed_fields = parse_block4_fields(block4_content)
        result["blocks"]["4"] = {
            "raw": block4_content,
            "fields": parsed_fields,
            "field_count": len(parsed_fields)
        }
        print(f"[PARSE] Block 4 parseado: {len(parsed_fields)} campos encontrados")
    else:
        result["warnings"].append("Block 4 (User Header) not found")
        print("[PARSE] WARNING: Block 4 no encontrado")
    
    return result


def parse_block1(block1_content: str) -> Dict:
    """Parsea el Block 1 (Basic Header Block)"""
    # Formato: F01BANKBEBBAXXX0000000000
    # F = Application ID, 01 = Service ID, BANKBEBBAXXX = LT Address, 0000000000 = Session Number, 0000 = Sequence Number
    return {
        "raw": block1_content,
        "application_id": block1_content[0] if len(block1_content) > 0 else None,
        "service_id": block1_content[1:3] if len(block1_content) > 2 else None,
        "lt_address": block1_content[3:15] if len(block1_content) > 14 else None,
        "session_number": block1_content[15:25] if len(block1_content) > 24 else None,
        "sequence_number": block1_content[25:29] if len(block1_content) > 28 else None
    }


def parse_block2(block2_content: str) -> Dict:
    """Parsea el Block 2 (Application Header Block)"""
    # Formato: I566BANKUS33XXXXN
    # I = Input, 566 = Message Type, BANKUS33XXXX = Receiver Address, N = Message Priority
    return {
        "raw": block2_content,
        "direction": block2_content[0] if len(block2_content) > 0 else None,
        "message_type": block2_content[1:4] if len(block2_content) > 3 else None,
        "receiver_address": block2_content[4:15] if len(block2_content) > 14 else None,
        "message_priority": block2_content[15] if len(block2_content) > 14 else None,
        "delivery_monitoring": block2_content[16] if len(block2_content) > 15 else None,
        "obsolescence_period": block2_content[17:19] if len(block2_content) > 18 else None
    }


def parse_block4_fields(block4_content: str) -> List[Dict]:
    """
    Parsea los campos del Block 4 (User Header Block).
    
    MEJORADO: Usa método robusto que captura TODOS los campos, incluso los no documentados.
    Maneja campos multilínea correctamente.
    """
    fields = []
    
    # Limpiar el contenido del bloque (remover el marcador de fin -} si está presente)
    block4_clean = block4_content.rstrip('-}').strip()
    
    # MÉTODO PRINCIPAL: Buscar todos los tags :TAG: y extraer sus valores
    # Patrón para encontrar todos los tags: :NN[A-Z]*:
    tag_pattern = r':(\d{2}[A-Z]*):'
    tag_matches = list(re.finditer(tag_pattern, block4_clean))
    
    if not tag_matches:
        print("[PARSE] WARNING: No se encontraron tags en Block 4")
        return fields
    
    print(f"[PARSE] Encontrados {len(tag_matches)} tags en Block 4")
    
    # Para cada tag, extraer su valor hasta el siguiente tag o fin del bloque
    for i, match in enumerate(tag_matches):
        tag = match.group(1)
        tag_start = match.end()  # Posición después de :
        
        # Determinar dónde termina el valor de este campo
        if i + 1 < len(tag_matches):
            # Hay otro tag después, el valor termina antes del siguiente tag
            next_tag_start = tag_matches[i + 1].start()
            value_raw = block4_clean[tag_start:next_tag_start]
        else:
            # Es el último tag, el valor va hasta el final
            value_raw = block4_clean[tag_start:]
        
        # Limpiar el valor
        value = value_raw.strip()
        # Remover el marcador de fin de bloque si está presente
        value = value.rstrip('-}').strip()
        # Remover saltos de línea al inicio y final, pero mantenerlos en el medio
        value = value.strip('\n\r')
        
        # Crear información del campo
        field_info = {
            "tag": tag,
            "raw_value": value,
            "parsed_value": parse_field_value(tag, value),
            "spec": MT566_FIELD_SPECS.get(tag, {})
        }
        
        fields.append(field_info)
        print(f"[PARSE] Campo {tag}: {value[:50]}{'...' if len(value) > 50 else ''}")
    
    # Eliminar duplicados (si hay múltiples ocurrencias del mismo tag, mantener todas pero marcarlas)
    # En SWIFT, algunos tags pueden aparecer múltiples veces (ej: 20C con diferentes qualifiers)
    seen_tags = {}
    unique_fields = []
    
    for field in fields:
        tag = field["tag"]
        if tag not in seen_tags:
            seen_tags[tag] = 1
            unique_fields.append(field)
        else:
            # Tag duplicado - puede ser válido (ej: múltiples 20C con diferentes qualifiers)
            seen_tags[tag] += 1
            # Agregar con sufijo para identificar
            field["occurrence"] = seen_tags[tag]
            unique_fields.append(field)
            print(f"[PARSE] Campo {tag} aparece {seen_tags[tag]} veces (puede ser válido)")
    
    # Logging final
    print(f"[PARSE] Total campos únicos detectados: {len(unique_fields)}")
    tags_found = [f['tag'] for f in unique_fields]
    print(f"[PARSE] Tags encontrados: {', '.join(tags_found)}")
    
    # Verificar si hay tags no documentados
    unknown_tags = [f['tag'] for f in unique_fields if not f.get('spec')]
    if unknown_tags:
        print(f"[PARSE] Tags no documentados encontrados: {', '.join(unknown_tags)}")
        print(f"[PARSE] Estos tags serán mostrados en la sección 'Campos Adicionales'")
    
    return unique_fields


def parse_field_value(tag: str, value: str) -> Dict:
    """
    Parsea el valor de un campo según su formato.
    
    Args:
        tag: Tag del campo (ej: "20", "23G", "98A")
        value: Valor crudo del campo
        
    Returns:
        dict: Valor parseado estructurado
    """
    parsed = {
        "original": value,
        "components": {}
    }
    
    spec = MT566_FIELD_SPECS.get(tag, {})
    
    # Campo 20: Reference (simple, opcional)
    if tag == "20":
        parsed["components"]["reference"] = value
    
    # Campo 20C: Reference with Qualifier
    elif tag == "20C":
        # Formato: QUALIFIER//REFERENCE
        if "//" in value:
            parts = value.split("//", 1)
            qualifier = parts[0]
            reference = parts[1] if len(parts) > 1 else ""
            parsed["components"]["qualifier"] = qualifier
            parsed["components"]["qualifier_description"] = spec.get("qualifiers", {}).get(qualifier, "")
            parsed["components"]["reference"] = reference
        else:
            parsed["components"]["value"] = value
    
    # Campo 23G: Function (simple)
    elif tag == "23G":
        parsed["components"]["function_code"] = value
        if value in spec.get("values", {}):
            parsed["components"]["function_description"] = spec["values"][value]
    
    # Campo 22F: Indicator (puede tener subcampo)
    elif tag == "22F":
        if "//" in value:
            parts = value.split("//", 1)
            parsed["components"]["indicator_code"] = parts[0]
            parsed["components"]["indicator_value"] = parts[1] if len(parts) > 1 else None
        else:
            parsed["components"]["indicator_code"] = value
        if value.split("//")[0] in spec.get("values", {}):
            parsed["components"]["indicator_description"] = spec["values"].get(value.split("//")[0])
    
    # Campo 98A: Date/Time (formato: SUBFIELD//YYYYMMDD)
    elif tag == "98A":
        if "//" in value:
            parts = value.split("//", 1)
            subfield = parts[0]
            date_str = parts[1] if len(parts) > 1 else ""
            parsed["components"]["subfield"] = subfield
            parsed["components"]["subfield_description"] = spec.get("subfields", {}).get(subfield, "")
            if len(date_str) == 8:
                try:
                    date_obj = datetime.strptime(date_str, "%Y%m%d")
                    parsed["components"]["date"] = date_obj.strftime("%Y-%m-%d")
                    parsed["components"]["date_iso"] = date_obj.isoformat()
                except ValueError:
                    parsed["components"]["date_raw"] = date_str
            else:
                parsed["components"]["date_raw"] = date_str
    
    # Campo 35B: Identification (puede tener ISIN)
    elif tag == "35B":
        # Buscar ISIN (12 caracteres alfanuméricos)
        isin_match = re.search(r'ISIN\s*([A-Z0-9]{12})', value)
        if isin_match:
            parsed["components"]["isin"] = isin_match.group(1)
        # Resto del texto
        description = re.sub(r'ISIN\s*[A-Z0-9]{12}\s*', '', value).strip()
        if description:
            parsed["components"]["description"] = description
    
    # Campo 36: Quantity (número con decimales opcionales)
    elif tag == "36":
        # Formato: número con coma como separador decimal
        try:
            if "," in value:
                parts = value.split(",")
                if len(parts) == 2:
                    parsed["components"]["quantity"] = float(f"{parts[0]}.{parts[1]}")
                else:
                    parsed["components"]["quantity_raw"] = value
            else:
                parsed["components"]["quantity"] = float(value)
        except (ValueError, TypeError) as e:
            parsed["components"]["quantity_raw"] = value
            parsed["components"]["parse_error"] = f"No se pudo convertir a número: {str(e)}"
            print(f"[PARSE] WARNING: No se pudo convertir cantidad '{value}' a float en campo {tag}: {e}")
    
    # Campo 19A: Amount (formato: SUBFIELD//número,decimales)
    # También puede tener formato: SUBFIELD/número (con un solo slash)
    elif tag == "19A":
        # Intentar primero con "//" (formato estándar)
        if "//" in value:
            parts = value.split("//", 1)
            subfield = parts[0]
            amount_str = parts[1] if len(parts) > 1 else ""
        # Si no, intentar con un solo "/" (formato alternativo)
        elif "/" in value:
            parts = value.split("/", 1)
            subfield = parts[0]
            amount_str = parts[1] if len(parts) > 1 else ""
        else:
            # Sin separador, asumir que todo el valor es numérico
            subfield = None
            amount_str = value
        
        if subfield:
            parsed["components"]["subfield"] = subfield
            parsed["components"]["subfield_description"] = spec.get("subfields", {}).get(subfield, "")
        
        # Intentar parsear el valor numérico de forma robusta
        try:
            if amount_str:
                if "," in amount_str:
                    amount_parts = amount_str.split(",")
                    if len(amount_parts) == 2:
                        parsed["components"]["amount"] = float(f"{amount_parts[0]}.{amount_parts[1]}")
                    else:
                        parsed["components"]["amount_raw"] = amount_str
                else:
                    parsed["components"]["amount"] = float(amount_str)
            else:
                parsed["components"]["amount"] = 0
        except (ValueError, TypeError) as e:
            parsed["components"]["amount_raw"] = amount_str
            parsed["components"]["parse_error"] = f"No se pudo convertir a número: {str(e)}"
            print(f"[PARSE] WARNING: No se pudo convertir amount '{amount_str}' a float en campo {tag}: {e}")
    
    # Campo 70E, 70C, 70D: Narrative (texto libre)
    elif tag in ["70E", "70C", "70D"]:
        parsed["components"]["narrative"] = value
    
    # Campo 16R: Start of Block
    elif tag == "16R":
        parsed["components"]["block_type"] = value
        block_types = spec.get("block_types", {})
        if value in block_types:
            parsed["components"]["block_description"] = block_types[value]
    
    # Campo 16S: End of Block
    elif tag == "16S":
        parsed["components"]["block_type"] = value
    
    # Campo 95P, 95Q, 95R: Party
    elif tag in ["95P", "95Q", "95R"]:
        if "//" in value:
            parts = value.split("//", 1)
            qualifier = parts[0]
            party_id = parts[1] if len(parts) > 1 else ""
            parsed["components"]["qualifier"] = qualifier
            parsed["components"]["qualifier_description"] = spec.get("subfields", {}).get(qualifier, "")
            parsed["components"]["party_identifier"] = party_id
        else:
            parsed["components"]["value"] = value
    
    # Campo 97A, 97B, 97C, 97D: Account
    elif tag in ["97A", "97B", "97C", "97D"]:
        if "//" in value:
            parts = value.split("//", 1)
            qualifier = parts[0]
            account = parts[1] if len(parts) > 1 else ""
            parsed["components"]["qualifier"] = qualifier
            parsed["components"]["qualifier_description"] = spec.get("subfields", {}).get(qualifier, "")
            parsed["components"]["account"] = account
        else:
            parsed["components"]["value"] = value
    
    # Campo 94B, 94C, 94F: Place
    elif tag in ["94B", "94C", "94F"]:
        if "//" in value:
            parts = value.split("//", 1)
            qualifier = parts[0]
            place = parts[1] if len(parts) > 1 else ""
            parsed["components"]["qualifier"] = qualifier
            parsed["components"]["qualifier_description"] = spec.get("subfields", {}).get(qualifier, "")
            parsed["components"]["place"] = place
        else:
            parsed["components"]["value"] = value
    
    # Campo 98B: Date/Time/Period (similar a 98A pero con más opciones)
    elif tag == "98B":
        if "//" in value:
            parts = value.split("//", 1)
            subfield = parts[0]
            date_str = parts[1] if len(parts) > 1 else ""
            parsed["components"]["subfield"] = subfield
            parsed["components"]["subfield_description"] = spec.get("subfields", {}).get(subfield, "")
            # Intentar parsear fecha si está presente
            if len(date_str) >= 8:
                try:
                    date_obj = datetime.strptime(date_str[:8], "%Y%m%d")
                    parsed["components"]["date"] = date_obj.strftime("%Y-%m-%d")
                    parsed["components"]["date_iso"] = date_obj.isoformat()
                except ValueError:
                    parsed["components"]["date_raw"] = date_str
            else:
                parsed["components"]["date_raw"] = date_str
    
    # Campo 12A, 12B, 12C: Type of Financial Instrument
    elif tag in ["12A", "12B", "12C"]:
        if "//" in value:
            parts = value.split("//", 1)
            parsed["components"]["type_code"] = parts[0]
            parsed["components"]["type_description"] = parts[1] if len(parts) > 1 else None
        else:
            parsed["components"]["type_code"] = value
    
    # Campo 13B: Number Identification (alternative format)
    elif tag == "13B":
        if "//" in value:
            parts = value.split("//", 1)
            qualifier = parts[0]
            number = parts[1] if len(parts) > 1 else ""
            parsed["components"]["qualifier"] = qualifier
            parsed["components"]["number"] = number
        else:
            parsed["components"]["value"] = value
    
    # Campo 25D: Status
    elif tag == "25D":
        if "//" in value:
            parts = value.split("//", 1)
            status_code = parts[0]
            status_desc = parts[1] if len(parts) > 1 else ""
            parsed["components"]["status_code"] = status_code
            parsed["components"]["status_description"] = spec.get("values", {}).get(status_code, "")
            parsed["components"]["status_text"] = status_desc
        else:
            parsed["components"]["status_code"] = value
            parsed["components"]["status_description"] = spec.get("values", {}).get(value, "")
    
    # Campo 36B, 36D: Quantity with qualifier
    # Formato puede ser: QUALIFIER//NUMBER o QUALIFIER/NUMBER (con uno o dos slashes)
    elif tag in ["36B", "36D"]:
        # Intentar primero con "//" (formato estándar)
        if "//" in value:
            parts = value.split("//", 1)
            qualifier = parts[0]
            quantity_str = parts[1] if len(parts) > 1 else ""
        # Si no, intentar con un solo "/" (formato alternativo)
        elif "/" in value:
            parts = value.split("/", 1)
            qualifier = parts[0]
            quantity_str = parts[1] if len(parts) > 1 else ""
        else:
            # Sin separador, asumir que todo el valor es numérico
            qualifier = None
            quantity_str = value
        
        if qualifier:
            parsed["components"]["qualifier"] = qualifier
        
        # Intentar parsear el valor numérico de forma robusta
        try:
            if quantity_str:
                # Manejar formato con coma como separador decimal
                if "," in quantity_str:
                    qty_parts = quantity_str.split(",")
                    if len(qty_parts) == 2:
                        parsed["components"]["quantity"] = float(f"{qty_parts[0]}.{qty_parts[1]}")
                    else:
                        # Formato inesperado, guardar como string
                        parsed["components"]["quantity_raw"] = quantity_str
                else:
                    # Intentar convertir directamente
                    parsed["components"]["quantity"] = float(quantity_str)
            else:
                parsed["components"]["quantity"] = 0
        except (ValueError, TypeError) as e:
            # Si falla la conversión, guardar el valor original
            parsed["components"]["quantity_raw"] = quantity_str
            parsed["components"]["parse_error"] = f"No se pudo convertir a número: {str(e)}"
            print(f"[PARSE] WARNING: No se pudo convertir cantidad '{quantity_str}' a float en campo {tag}: {e}")
    
    # Campo 92B, 92C, 92D: Rate (alternative formats)
    # Formato puede ser: QUALIFIER//NUMBER o QUALIFIER/NUMBER (con uno o dos slashes)
    elif tag in ["92B", "92C", "92D"]:
        # Intentar primero con "//" (formato estándar)
        if "//" in value:
            parts = value.split("//", 1)
            qualifier = parts[0]
            rate_str = parts[1] if len(parts) > 1 else ""
        # Si no, intentar con un solo "/" (formato alternativo)
        elif "/" in value:
            parts = value.split("/", 1)
            qualifier = parts[0]
            rate_str = parts[1] if len(parts) > 1 else ""
        else:
            # Sin separador, guardar como valor completo
            qualifier = None
            rate_str = None
            parsed["components"]["value"] = value
        
        if qualifier:
            parsed["components"]["qualifier"] = qualifier
        
        # Intentar parsear el valor numérico de forma robusta
        if rate_str:
            try:
                if "," in rate_str:
                    rate_parts = rate_str.split(",")
                    if len(rate_parts) == 2:
                        parsed["components"]["rate"] = float(f"{rate_parts[0]}.{rate_parts[1]}")
                    else:
                        parsed["components"]["rate_raw"] = rate_str
                else:
                    parsed["components"]["rate"] = float(rate_str)
            except (ValueError, TypeError) as e:
                parsed["components"]["rate_raw"] = rate_str
                parsed["components"]["parse_error"] = f"No se pudo convertir a número: {str(e)}"
                print(f"[PARSE] WARNING: No se pudo convertir rate '{rate_str}' a float en campo {tag}: {e}")
    
    # Campo 90B, 90C: Price (alternative formats)
    # Formato puede ser: QUALIFIER//NUMBER o QUALIFIER/NUMBER (con uno o dos slashes)
    elif tag in ["90B", "90C"]:
        # Intentar primero con "//" (formato estándar)
        if "//" in value:
            parts = value.split("//", 1)
            qualifier = parts[0]
            price_str = parts[1] if len(parts) > 1 else ""
        # Si no, intentar con un solo "/" (formato alternativo)
        elif "/" in value:
            parts = value.split("/", 1)
            qualifier = parts[0]
            price_str = parts[1] if len(parts) > 1 else ""
        else:
            # Sin separador, guardar como valor completo
            qualifier = None
            price_str = None
            parsed["components"]["value"] = value
        
        if qualifier:
            parsed["components"]["qualifier"] = qualifier
        
        # Intentar parsear el valor numérico de forma robusta
        if price_str:
            try:
                if "," in price_str:
                    price_parts = price_str.split(",")
                    if len(price_parts) == 2:
                        parsed["components"]["price"] = float(f"{price_parts[0]}.{price_parts[1]}")
                    else:
                        parsed["components"]["price_raw"] = price_str
                else:
                    parsed["components"]["price"] = float(price_str)
            except (ValueError, TypeError) as e:
                parsed["components"]["price_raw"] = price_str
                parsed["components"]["parse_error"] = f"No se pudo convertir a número: {str(e)}"
                print(f"[PARSE] WARNING: No se pudo convertir price '{price_str}' a float en campo {tag}: {e}")
    
    # Campo 99A, 99B: Number Count
    elif tag in ["99A", "99B"]:
        if "//" in value:
            parts = value.split("//", 1)
            qualifier = parts[0]
            count = parts[1] if len(parts) > 1 else ""
            parsed["components"]["qualifier"] = qualifier
            parsed["components"]["count"] = int(count) if count.isdigit() else count
        else:
            parsed["components"]["value"] = value
    
    # Por defecto, guardar el valor tal cual
    else:
        parsed["components"]["value"] = value
    
    return parsed


def validate_message(parsed_message: Dict) -> Dict:
    """
    Valida el mensaje parseado según las especificaciones MT566.
    
    Args:
        parsed_message: Mensaje parseado
        
    Returns:
        dict: Resultado de validación con errores y advertencias
    """
    validation = {
        "is_valid": True,
        "errors": [],
        "warnings": [],
        "mandatory_fields_present": [],
        "mandatory_fields_missing": []
    }
    
    # Validar Block 2 (debe contener MT566)
    if "2" in parsed_message["blocks"]:
        msg_type = parsed_message["blocks"]["2"].get("message_type")
        if msg_type != "566":
            validation["errors"].append(f"Invalid message type: {msg_type}, expected 566")
            validation["is_valid"] = False
    
    # Validar campos obligatorios según especificación MT566
    fields = parsed_message.get("blocks", {}).get("4", {}).get("fields", [])
    field_tags = [f["tag"] for f in fields]
    
    # Según la especificación MT566:
    # - Campo 23G (Function of the Message) es obligatorio en Sequence A
    # - Campo 20C con qualifier CORP o SEME es obligatorio en Sequence A (pero 20 simple no lo es)
    # - Otros campos son opcionales según la secuencia
    
    mandatory_fields_required = {
        "23G": "Function of the Message (mandatory in Sequence A)"
    }
    
    # Verificar campo 23G
    if "23G" not in field_tags:
        validation["mandatory_fields_missing"].append("23G")
        validation["errors"].append("Mandatory field 23G (Function of the Message) is missing - required in Sequence A")
        validation["is_valid"] = False
    else:
        validation["mandatory_fields_present"].append("23G")
    
    # Verificar campo 20C con qualifier CORP o SEME (obligatorio en Sequence A)
    # Si hay campo 20C, verificar que tenga qualifier CORP o SEME
    has_20c_corp = False
    has_20c_seme = False
    
    for field in fields:
        if field["tag"] == "20C":
            value = field["raw_value"]
            if "//" in value:
                qualifier = value.split("//")[0]
                if qualifier == "CORP":
                    has_20c_corp = True
                elif qualifier == "SEME":
                    has_20c_seme = True
    
    # Campo 20C con CORP o SEME es obligatorio en Sequence A
    # Pero si hay campo 20 simple, puede ser aceptable en algunos casos
    if not has_20c_corp and not has_20c_seme:
        # Solo advertir si no hay ningún campo de referencia
        if "20" not in field_tags and "20C" not in field_tags:
            validation["warnings"].append("No reference field found (20C with CORP/SEME recommended in Sequence A, or field 20)")
        elif "20C" in field_tags:
            # Hay 20C pero sin qualifier CORP o SEME
            validation["warnings"].append("Field 20C found but without qualifier CORP or SEME (recommended in Sequence A)")
    
    # Validar otros campos marcados como obligatorios en la especificación
    for tag, spec in MT566_FIELD_SPECS.items():
        if spec.get("mandatory", False) and tag not in ["20", "20C"]:  # Excluir 20 y 20C del check automático
            if tag in field_tags:
                if tag not in validation["mandatory_fields_present"]:
                    validation["mandatory_fields_present"].append(tag)
            else:
                if tag not in validation["mandatory_fields_missing"]:
                    validation["mandatory_fields_missing"].append(tag)
                    validation["errors"].append(f"Mandatory field {tag} ({spec['name']}) is missing")
                    validation["is_valid"] = False
    
    # Validar formato de campos
    for field in fields:
        tag = field["tag"]
        value = field["raw_value"]
        spec = MT566_FIELD_SPECS.get(tag, {})
        
        if spec:
            # Validaciones básicas según formato
            format_spec = spec.get("format", "")
            
            # Validar campo 23G (debe ser código válido)
            if tag == "23G" and value not in spec.get("values", {}):
                validation["warnings"].append(f"Field {tag}: Unknown function code '{value}'")
            
            # Validar campo 22F (debe ser código válido si tiene valores conocidos)
            if tag == "22F":
                indicator_code = value.split("//")[0] if "//" in value else value
                if indicator_code not in spec.get("values", {}):
                    validation["warnings"].append(f"Field {tag}: Unknown indicator code '{indicator_code}'")
    
    return validation


def generate_markdown_report(parsed_message: Dict, validation: Dict, llm_analysis: Optional[str] = None) -> str:
    """
    Genera un reporte completo en Markdown con todos los detalles del mensaje.
    
    Args:
        parsed_message: Mensaje parseado
        validation: Resultado de validación
        llm_analysis: Análisis adicional del LLM (opcional)
        
    Returns:
        str: Reporte en formato Markdown
    """
    report = []
    
    # Encabezado
    report.append("# Análisis Completo de Mensaje SWIFT MT566\n")
    report.append(f"**Fecha de análisis**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    report.append("---\n")
    
    # Estado de validación
    report.append("## Estado de Validación\n")
    if validation["is_valid"]:
        report.append("✅ **Mensaje válido**\n")
    else:
        report.append("❌ **Mensaje inválido**\n")
    
    if validation["errors"]:
        report.append("\n### Errores\n")
        for error in validation["errors"]:
            report.append(f"- ❌ {error}\n")
    
    if validation["warnings"]:
        report.append("\n### Advertencias\n")
        for warning in validation["warnings"]:
            report.append(f"- ⚠️ {warning}\n")
    
    report.append("\n---\n")
    
    # Bloques SWIFT
    report.append("## Bloques SWIFT\n")
    
    # Block 1: Basic Header
    if "1" in parsed_message["blocks"]:
        block1 = parsed_message["blocks"]["1"]
        report.append("### Block 1: Basic Header Block\n")
        report.append(f"- **Raw**: `{block1['raw']}`\n")
        report.append(f"- **Application ID**: {block1.get('application_id', 'N/A')}\n")
        report.append(f"- **Service ID**: {block1.get('service_id', 'N/A')}\n")
        report.append(f"- **LT Address**: {block1.get('lt_address', 'N/A')}\n")
        report.append(f"- **Session Number**: {block1.get('session_number', 'N/A')}\n")
        report.append(f"- **Sequence Number**: {block1.get('sequence_number', 'N/A')}\n")
        report.append("\n")
    
    # Block 2: Application Header
    if "2" in parsed_message["blocks"]:
        block2 = parsed_message["blocks"]["2"]
        report.append("### Block 2: Application Header Block\n")
        report.append(f"- **Raw**: `{block2['raw']}`\n")
        report.append(f"- **Direction**: {block2.get('direction', 'N/A')}\n")
        report.append(f"- **Message Type**: {block2.get('message_type', 'N/A')} (MT566 = Corporate Action Notification)\n")
        report.append(f"- **Receiver Address**: {block2.get('receiver_address', 'N/A')}\n")
        report.append(f"- **Message Priority**: {block2.get('message_priority', 'N/A')}\n")
        report.append("\n")
    
    # Block 4: User Header (Campos)
    if "4" in parsed_message["blocks"]:
        report.append("### Block 4: User Header Block - Campos Detallados\n")
        
        fields = parsed_message["blocks"]["4"]["fields"]
        
        # Separar campos conocidos y desconocidos
        known_fields = [f for f in fields if f.get("spec")]
        unknown_fields = [f for f in fields if not f.get("spec")]
        
        # Mostrar campos conocidos
        for field in known_fields:
            tag = field["tag"]
            spec = field.get("spec", {})
            parsed = field.get("parsed_value", {})
            
            report.append(f"#### Campo {tag}: {spec.get('name', 'Unknown Field')}\n")
            
            if spec:
                report.append(f"**Descripción**: {spec.get('description', 'N/A')}\n")
                report.append(f"**Formato**: `{spec.get('format', 'N/A')}`\n")
                report.append(f"**Obligatorio**: {'Sí' if spec.get('mandatory', False) else 'No'}\n")
            
            report.append(f"\n**Valor Original**: `{field['raw_value']}`\n")
            
            # Mostrar componentes parseados
            components = parsed.get("components", {})
            if components:
                report.append("\n**Componentes Parseados**:\n")
                for key, value in components.items():
                    if value:
                        report.append(f"- **{key.replace('_', ' ').title()}**: {value}\n")
            
            # Mostrar valores posibles si aplica
            if spec.get("values"):
                report.append("\n**Valores Posibles**:\n")
                for code, desc in list(spec["values"].items())[:10]:  # Mostrar primeros 10
                    report.append(f"- `{code}`: {desc}\n")
                if len(spec["values"]) > 10:
                    report.append(f"- ... y {len(spec['values']) - 10} más\n")
            
            report.append("\n---\n")
        
        # Mostrar campos desconocidos (no en especificación)
        if unknown_fields:
            report.append("### Campos Adicionales (No en Especificación)\n")
            report.append("*Nota: Estos campos fueron encontrados en el mensaje pero no están documentados en la especificación base.*\n\n")
            for field in unknown_fields:
                tag = field["tag"]
                report.append(f"#### Campo {tag}: Campo No Documentado\n")
                report.append(f"**Valor Original**: `{field['raw_value']}`\n")
                parsed = field.get("parsed_value", {})
                components = parsed.get("components", {})
                if components:
                    report.append("\n**Componentes Parseados**:\n")
                    for key, value in components.items():
                        if value:
                            report.append(f"- **{key.replace('_', ' ').title()}**: {value}\n")
                report.append("\n---\n")
    
    # Campos obligatorios
    if validation["mandatory_fields_present"] or validation["mandatory_fields_missing"]:
        report.append("## Campos Obligatorios\n")
        
        if validation["mandatory_fields_present"]:
            report.append("### ✅ Presentes\n")
            for tag in validation["mandatory_fields_present"]:
                spec = MT566_FIELD_SPECS.get(tag, {})
                report.append(f"- **{tag}**: {spec.get('name', 'Unknown')}\n")
        
        if validation["mandatory_fields_missing"]:
            report.append("\n### ❌ Faltantes\n")
            for tag in validation["mandatory_fields_missing"]:
                spec = MT566_FIELD_SPECS.get(tag, {})
                report.append(f"- **{tag}**: {spec.get('name', 'Unknown')}\n")
        
        report.append("\n---\n")
    
    # Análisis del LLM (si está disponible)
    if llm_analysis:
        report.append("## Análisis Adicional (LLM)\n")
        report.append(llm_analysis)
        report.append("\n---\n")
    
    # Mensaje original
    report.append("## Mensaje Original\n")
    report.append("```\n")
    report.append(parsed_message["raw_message"])
    report.append("\n```\n")
    
    return "".join(report)


def analyze_with_llm(swift_message: str, parsed_message: Dict) -> Optional[str]:
    """
    Usa Ollama LLM para generar un análisis adicional del mensaje.
    OPTIMIZADO: Prompt más corto y directo para evitar timeouts.
    
    Args:
        swift_message: Mensaje SWIFT original
        parsed_message: Mensaje parseado (para contexto)
        
    Returns:
        str: Análisis del LLM o None si falla
    """
    # Preparar contexto simplificado (solo campos clave, sin JSON completo)
    fields_summary = []
    if "4" in parsed_message.get("blocks", {}):
        for field in parsed_message["blocks"]["4"]["fields"]:
            tag = field["tag"]
            name = field.get("spec", {}).get("name", "Unknown")
            value = field["raw_value"]
            # Solo agregar información esencial
            fields_summary.append(f"- {tag} ({name}): {value}")
    
    fields_text = "\n".join(fields_summary) if fields_summary else "No fields found"
    
    # Prompt optimizado - más corto y directo
    prompt = f"""Analiza este mensaje SWIFT MT566 y responde en Markdown:

**Mensaje:**
```
{swift_message.strip()}
```

**Campos principales:**
{fields_text}

**Proporciona:**
1. Resumen: ¿Qué acción corporativa se notifica?
2. Campos críticos: Referencia, función, tipo, fechas, instrumento, cantidades
3. Implicaciones: ¿Qué debe hacer el receptor?
4. Validaciones: ¿Algo inusual?

Respuesta concisa en Markdown."""

    try:
        # Intentar usar configuración de Ollama desde config.json
        try:
            from config import get_config
            config = get_config()
            ollama_url = config.ollama_url
            ollama_model = config.ollama_model
            ollama_timeout = config.ollama_timeout
            
            # Convertir URL de /api/generate a /v1/chat/completions si es necesario
            if '/api/generate' in ollama_url:
                ollama_url = ollama_url.replace('/api/generate', '/v1/chat/completions')
            elif '/v1/chat/completions' not in ollama_url:
                ollama_url = ollama_url.rstrip('/') + '/v1/chat/completions'
        except:
            # Fallback a valores por defecto
            ollama_url = OLLAMA_API_URL
            ollama_model = "llama3.3"
            ollama_timeout = 60  # Aumentar timeout por defecto
        
        data = {
            "model": ollama_model,
            "messages": [
                {"role": "user", "content": prompt}
            ],
            "max_tokens": 800,  # Reducido de 2000 a 800 (suficiente para análisis conciso)
            "temperature": 0.2,  # Más determinístico
            "stream": False
        }
        
        print(f"   [LLM] Llamando a Ollama (modelo: {ollama_model}, timeout: {ollama_timeout}s)...")
        response = requests.post(ollama_url, json=data, timeout=ollama_timeout)
        
        if response.status_code == 200:
            result = response.json()
            content = result.get('choices', [{}])[0].get('message', {}).get('content', '')
            if content:
                return content
            else:
                print(f"[WARNING] LLM returned empty response")
                return None
        else:
            print(f"[WARNING] LLM analysis failed: {response.status_code}")
            print(f"[WARNING] Response: {response.text[:200]}")
            return None
    except requests.exceptions.Timeout:
        print(f"[WARNING] LLM timeout after {ollama_timeout if 'ollama_timeout' in locals() else 60}s")
        print(f"[WARNING] El análisis LLM es opcional, continuando sin él...")
        return None
    except Exception as e:
        print(f"[WARNING] Error calling LLM: {e}")
        import traceback
        traceback.print_exc()
        return None


def main():
    """Función principal"""
    # Tu mensaje SWIFT MT566
    swift_message = """
{1:F01BANKBEBBAXXX0000000000}{2:I566BANKUS33XXXXN}{4:
:20:REFERENCE123
:23G:NEWM
:22F:CAWU
:98A::STAT//20251125
:35B:ISIN US1234567890
:36:100,50
-}
"""
    
    print("=" * 80)
    print("ANÁLISIS RIGUROSO DE MENSAJE SWIFT MT566")
    print("=" * 80)
    print()
    
    # Paso 1: Parsear mensaje
    print("[1/4] Parseando mensaje SWIFT...")
    parsed_message = parse_swift_message(swift_message)
    print(f"   ✓ Bloques encontrados: {list(parsed_message['blocks'].keys())}")
    print(f"   ✓ Campos encontrados: {len(parsed_message.get('blocks', {}).get('4', {}).get('fields', []))}")
    
    # Paso 2: Validar mensaje
    print("\n[2/4] Validando mensaje...")
    validation = validate_message(parsed_message)
    if validation["is_valid"]:
        print("   ✓ Mensaje válido")
    else:
        print(f"   ✗ Mensaje inválido ({len(validation['errors'])} errores)")
    
    if validation["warnings"]:
        print(f"   ⚠ {len(validation['warnings'])} advertencias")
    
    # Paso 3: Análisis con LLM
    print("\n[3/4] Generando análisis con LLM...")
    llm_analysis = analyze_with_llm(swift_message, parsed_message)
    if llm_analysis:
        print("   ✓ Análisis LLM generado")
    else:
        print("   ⚠ Análisis LLM no disponible (continuando sin él)")
    
    # Paso 4: Generar reporte
    print("\n[4/4] Generando reporte Markdown...")
    report = generate_markdown_report(parsed_message, validation, llm_analysis)
    
    # Guardar reporte
    output_file = f"MT566_analysis_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(report)
    
    print(f"   ✓ Reporte guardado en: {output_file}")
    
    # Mostrar resumen en consola
    print("\n" + "=" * 80)
    print("RESUMEN")
    print("=" * 80)
    print(f"Estado: {'✅ VÁLIDO' if validation['is_valid'] else '❌ INVÁLIDO'}")
    print(f"Campos encontrados: {len(parsed_message.get('blocks', {}).get('4', {}).get('fields', []))}")
    print(f"Campos obligatorios presentes: {len(validation['mandatory_fields_present'])}")
    print(f"Campos obligatorios faltantes: {len(validation['mandatory_fields_missing'])}")
    print(f"Errores: {len(validation['errors'])}")
    print(f"Advertencias: {len(validation['warnings'])}")
    print(f"\nReporte completo disponible en: {output_file}")
    print("=" * 80)


if __name__ == "__main__":
    main()
