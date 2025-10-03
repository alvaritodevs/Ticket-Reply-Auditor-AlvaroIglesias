# 🤖 LLM-Based Ticket Reply Evaluation

Este proyecto implementa una solución en Python para auditar automáticamente las respuestas de soporte generadas por IA, utilizando la API de **OpenAI (GPT-4o)**. El script lee un archivo CSV con tickets y respuestas, evalúa cada par en función del contenido y el formato, y genera un nuevo CSV con las puntuaciones y explicaciones de la auditoría.

## 📋 Requisitos del Sistema

Para ejecutar este proyecto, necesitas tener instalado lo siguiente:

* **Python 3.8+**
* **Clave API de OpenAI**

### Dependencias de Python

Las bibliotecas necesarias se gestionan a través de `requirements.txt`:

```bash
pip install -r requirements.txt