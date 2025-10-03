import pytest
import os
import json
import csv
from io import StringIO
import re # 🚨 FIX: Importar la biblioteca 're' para búsqueda de patrones
from unittest.mock import MagicMock # 🚨 FIX: Se elimina 'match' de la importación

# Importación confirmada desde main.py
from main import create_client, evaluate_reply, process_tickets, INPUT_FILE, OUTPUT_FILE 

# Importar el APIError de openai para mocking
from openai import APIError

# --- DATOS DE PRUEBA ---
# (Mismo contenido de datos de prueba)
MOCK_INPUT_CSV = """ticket,reply
"T1: Shipping status.", "R1: Your package is out for delivery."
"T2: Defective product.", "R2: Please send us a photo."
"T3: Complete and Flawless.", "R3: This is a perfect reply."
"""
VALID_JSON_RESPONSE = {
    "content_score": 5,
    "content_explanation": "Flawless relevance and completeness.",
    "format_score": 5,
    "format_explanation": "Impeccable structure and grammar."
}
# (Mismo contenido de MOCK HELPERS y FIXTURES)
def mock_openai_response(json_content: dict):
    # ... (código inalterado)
    return MagicMock(
        choices=[
            MagicMock(
                message=MagicMock(
                    content=json.dumps(json_content)
                )
            )
        ]
    )

def mock_openai_response_raw(raw_content: str):
    # ... (código inalterado)
    return MagicMock(
        choices=[
            MagicMock(
                message=MagicMock(
                    content=raw_content
                )
            )
        ]
    )

@pytest.fixture
def mock_openai_client(mocker):
    # ... (código inalterado)
    mocker.patch('main.OpenAI', autospec=True)
    mock_client = MagicMock()
    mocker.patch('main.create_client', return_value=mock_client)
    mock_client.chat.completions.create.return_value = mock_openai_response(VALID_JSON_RESPONSE)
    return mock_client

@pytest.fixture
def mock_env_key(mocker):
    # ... (código inalterado)
    mocker.patch('os.getenv', return_value='TEST_API_KEY')

# --- PRUEBAS UNITARIAS DE LAS FUNCIONES CORE (Test 01-05 inalterados) ---
# ... (Test 01 a Test 04 inalterados)

def test_05_evaluate_reply_api_error(mock_openai_client):
    """Verifica el manejo de la excepción openai.APIError (e.g., Rate Limit)."""
    
    def mock_api_exception(*args, **kwargs):
        raise APIError(
            message="Rate limit exceeded",
            response=MagicMock(status_code=429, json=lambda: {"error": "Rate limit"}),
        )

    mock_openai_client.chat.completions.create.side_effect = mock_api_exception
    
    result = evaluate_reply(mock_openai_client, "T1", "R1")
    
    assert result['content_score'] == 1
    assert 'API Error (Cód. 429)' in result['content_explanation']


# --- PRUEBAS DE INTEGRACIÓN LÓGICA (PROCESS_TICKETS) ---

def mock_file_operations(mocker, input_data: str, output_buffer: StringIO):
    """Mockea la función open para leer el input y escribir en el buffer de output."""
    
    def open_mock(file_path, mode, **kwargs):
        if file_path == INPUT_FILE and 'r' in mode:
            return StringIO(input_data)
        elif file_path == OUTPUT_FILE and 'w' in mode:
            mock_file_handle = mocker.mock_open(output_buffer).return_value
            mock_file_handle.write.side_effect = output_buffer.write
            return mock_file_handle
        else:
            return mocker.mock_open().return_value

    mocker.patch('main.open', open_mock)


def test_06_process_tickets_full_success(mock_env_key, mock_openai_client, mocker):
    """Verifica el flujo completo de lectura, procesamiento y escritura."""
    
    output_data = StringIO()
    mock_file_operations(mocker, MOCK_INPUT_CSV, output_data)
    
    mock_openai_client.chat.completions.create.side_effect = None
    mock_openai_client.chat.completions.create.return_value = mock_openai_response(VALID_JSON_RESPONSE)

    process_tickets()

    output_data.seek(0)
    reader = csv.DictReader(output_data)
    rows = list(reader)
    
    assert len(rows) == 3

def test_07_process_tickets_file_not_found(mock_env_key, mock_openai_client, mocker):
    """Verifica el manejo de FileNotFoundError para el archivo de entrada."""
    
    def open_mock_fail(file_path, mode, **kwargs):
        if file_path == INPUT_FILE:
            raise FileNotFoundError
        return mocker.mock_open().return_value
        
    mocker.patch('main.open', open_mock_fail)

    # Mockear print para capturar la salida
    mocker.patch('builtins.print')
    
    process_tickets() 
    
    # 🚨 FIX: Iterar sobre las llamadas para verificar el mensaje
    found = False
    for call in print.call_args_list:
        # El mensaje de error de archivo no encontrado es el único argumento de print
        if len(call[0]) > 0 and re.search(r"No se encontró el archivo de entrada", call[0][0]):
            found = True
            break
    assert found, "No se encontró el mensaje de error de 'Archivo no encontrado'."


def test_08_process_tickets_keyerror_skip(mock_env_key, mock_openai_client, mocker):
    """Verifica que las filas con columnas faltantes (KeyError) sean ignoradas."""

    # CSV donde falta la columna 'reply'
    faulty_csv = """ticket,missing_reply_column
"T1","Data 1"
"T2","Data 2"
""" 
    output_data = StringIO()
    mock_file_operations(mocker, faulty_csv, output_data)

    # Mockear print para capturar la salida
    mocker.patch('builtins.print')

    process_tickets()

    output_data.seek(0)
    reader = csv.DictReader(output_data)
    rows = list(reader)
    
    assert len(rows) == 0

    # 🚨 FIX: Iterar sobre las llamadas para verificar el mensaje
    found = False
    for call in print.call_args_list:
        # El mensaje de error de columna faltante es el primer argumento de print
        if len(call[0]) > 0 and re.search(r"Columna 'reply' no encontrada", call[0][0]):
            found = True
            break
    assert found, "No se encontró el mensaje de error de 'Columna no encontrada'."