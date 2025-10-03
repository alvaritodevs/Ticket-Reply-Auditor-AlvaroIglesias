import os
import csv
import json
import sys
from dotenv import load_dotenv

# --- Manejo de Dependencias ---
try:
    from openai import OpenAI
    # Importar APIError de OpenAI para manejar fallos de conexión, límites de tasa, etc.
    from openai import APIError 
except ImportError:
    print("ERROR de Dependencias: Las bibliotecas 'openai' o 'python-dotenv' no están instaladas.")
    print("Por favor, ejecuta: pip install openai python-dotenv")
    sys.exit(1)


# --- CONFIGURACIÓN ---
INPUT_FILE = "tickets.csv"
OUTPUT_FILE = "tickets_evaluated_openai_final.csv"
LLM_MODEL = "gpt-4o" # Modelo de OpenAI recomendado para tareas JSON
# ---------------------

def create_client():
    """
    Inicializa y devuelve el cliente de OpenAI, verificando la clave API.
    Maneja el Error de Configuración (Clave API Faltante).
    """
    load_dotenv()
    # Ahora busca la clave estándar de OpenAI
    api_key = os.getenv("OPENAI_API_KEY") 
    
    # Manejo de Clave API Faltante/No Válida
    if not api_key:
        raise ValueError(
            "ERROR de Configuración: La clave API de OpenAI (OPENAI_API_KEY) no está configurada en el archivo .env o en el entorno."
        )
    # Inicializa el cliente de OpenAI
    return OpenAI(api_key=api_key)

def create_evaluation_prompt(ticket: str, reply: str) -> list[dict]:
    """
    Genera el array de mensajes (System + User) requerido por la API de OpenAI (Chat Completions).
    """
    system_instruction = """
You are a **highly critical and uncompromising Quality Assurance Auditor** for customer support replies. Your *sole* responsibility is to rigorously audit the provided REPLY against the customer TICKET, focusing specifically on detecting flaws and demanding excellence.

**Strict Scoring Guidelines (Scale 1-5):**
The default score is **2**; only assign 5 if the reply is truly flawless.

1.  **Content (Relevance, Accuracy, Completeness):**
    * 1: Severely incorrect, completely irrelevant, or outright damaging to customer relations.
    * 3: Generally correct but vague, incomplete, or requires immediate follow-up for missing detail.
    * 5: Flawless. Exhibits perfect relevance, accuracy, and absolute completeness in addressing the ticket.

2.  **Format (Clarity, Structure, Grammar/Spelling):**
    * 1: Incoherent, unprofessional, or contains multiple severe grammatical/spelling errors.
    * 3: Acceptable, but structure is weak, or contains minor errors (e.g., typos, awkward phrasing, punctuation misuse).
    * 5: Impeccable. Clear, professionally structured, and absolutely free of errors.

Your response must be strict and **EXCLUSIVELY a valid JSON object**, with no preceding or trailing text, headers, or explanations outside the JSON block.

**Required JSON Output Format:**
{
  "content_score": <integer score 1-5>,
  "content_explanation": "<one or two sentence explanation, focusing on the main flaw>",
  "format_score": <integer score 1-5>,
  "format_explanation": "<one or two sentence explanation, focusing on the main flaw>"
}
"""
    user_prompt = f"""
Evaluate the following ticket and reply pair:
TICKET: "{ticket}"
REPLY: "{reply}"
"""
    # Retorna la lista de mensajes estructurados
    return [
        {"role": "system", "content": system_instruction},
        {"role": "user", "content": user_prompt}
    ]

def evaluate_reply(client: OpenAI, ticket: str, reply: str) -> dict:
    """
    Llama a la API de OpenAI, manejando Fallos de Servicio y Salidas JSON Malformadas.
    """
    messages = create_evaluation_prompt(ticket, reply)
    
    try:
        # Uso de client.chat.completions.create para OpenAI
        response = client.chat.completions.create(
            model=LLM_MODEL,
            messages=messages,
            # Parámetro crucial para forzar la salida JSON en OpenAI
            response_format={"type": "json_object"} 
        )
        
        # Extraer el contenido del mensaje de la respuesta
        json_output = response.choices[0].message.content.strip()
        
        # Manejo de Salida JSON Malformada (json.JSONDecodeError)
        return json.loads(json_output)

    except APIError as e:
        # Manejo de Fallo de Servicio OpenAI (incluye RateLimitError, AuthenticationError, etc.)
        # Se asume que el objeto de error de OpenAI tiene status_code o similar
        print(f"  [Error API]: Fallo de servicio ({e.status_code if hasattr(e, 'status_code') else 'N/A'}).")
        return {
            "content_score": 1,
            "content_explanation": f"API Error (Cód. {e.status_code if hasattr(e, 'status_code') else '500'}): Fallo de conexión o servicio.",
            "format_score": 1,
            "format_explanation": "Error de servicio (API). No se pudo evaluar."
        }
        
    except json.JSONDecodeError as e:
        # Manejo de fallos en el formato JSON
        print(f"  [Error JSON]: Respuesta no válida recibida. {e}")
        return {
            "content_score": 1,
            "content_explanation": "Error de parseo JSON: El modelo no devolvió el formato solicitado.",
            "format_score": 1,
            "format_explanation": "El modelo rompió el formato JSON estricto."
        }
        
    except Exception as e:
        # Captura de Error Inesperado (general)
        print(f"  [Error Inesperado]: {e}")
        return {
            "content_score": 1,
            "content_explanation": f"Error inesperado durante la llamada: {str(e)}",
            "format_score": 1,
            "format_explanation": "Error inesperado."
        }

def process_tickets():
    """
    Función principal que maneja la lectura de archivos, el bucle de evaluación y la escritura de la salida.
    """
    print(f"Iniciando evaluación con OpenAI. Leyendo: {INPUT_FILE}")

    # Manejo de Error de Configuración (Clave API)
    try:
        client = create_client()
    except ValueError as e:
        print(f"🚫 ERROR de Configuración: {e}")
        return

    # Manejo de Error de Archivo de Entrada No Encontrado
    try:
        with open(INPUT_FILE, mode='r', newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            # Leer todas las filas del archivo
            rows = list(reader) 
    except FileNotFoundError:
        print(f"\n🚫 ERROR de Archivo: No se encontró el archivo de entrada '{INPUT_FILE}'. Asegúrate de que está en la misma ubicación.")
        return
    except Exception as e:
        print(f"\n🚫 ERROR de Lectura: Fallo al leer o parsear el archivo CSV: {e}")
        return

    evaluated_tickets = []
    
    # Procesar cada fila
    for i, row in enumerate(rows):
        
        # Manejo de Error de Columna Faltante en la entrada (KeyError)
        try:
            ticket = row['ticket']
            reply = row['reply']
        except KeyError as e:
            # Si una fila tiene un formato malo, la ignoramos y continuamos
            print(f"🚫 ERROR de Datos (Fila #{i+1}): Columna {e} no encontrada en el CSV de entrada. Saltando esta fila.")
            continue
        
        print(f"\n-> Evaluando Ticket #{i+1}...")
        
        evaluation = evaluate_reply(client, ticket, reply)
        
        # Combinar los datos originales con la evaluación
        evaluated_row = {
            'ticket': ticket,
            'reply': reply,
            # Se usa .get() para evitar KeyError si el JSON de error es incompleto
            'content_score': evaluation.get('content_score', 1),
            'content_explanation': evaluation.get('content_explanation', 'Error'),
            'format_score': evaluation.get('format_score', 1),
            'format_explanation': evaluation.get('format_explanation', 'Error')
        }
        evaluated_tickets.append(evaluated_row)
    
    # Escribir el nuevo archivo CSV
    fieldnames = ['ticket', 'reply', 'content_score', 'content_explanation', 'format_score', 'format_explanation']
    
    # Manejo de Fallo al Escribir el CSV Final (Error de Persistencia)
    try:
        with open(OUTPUT_FILE, 'w', newline='', encoding='utf-8') as csvfile:
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(evaluated_tickets)
        print(f"\n✅ Proceso completado. Resultados guardados en: {OUTPUT_FILE}")
    except Exception as e:
        print(f"\n🚫 ERROR de Persistencia: Fallo al escribir el archivo CSV: {e}")

if __name__ == "__main__":
    process_tickets()