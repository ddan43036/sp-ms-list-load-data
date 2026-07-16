import json
import os
from google.cloud import pubsub_v1
import functions_framework

PROJECT_ID = os.environ.get('PROJECT_ID')
TOPIC_ID = os.environ.get('TOPIC_ID') # nombre pub/sub
API_KEY = os.environ.get('API_KEY')


publisher = pubsub_v1.PublisherClient()
topic_path = publisher.topic_path(PROJECT_ID, TOPIC_ID)

@functions_framework.http
def orquestador(request):
    # 1. Recibir datos de Power Automate
    request_json = request.get_json(silent=True)

    request_api_key = request.headers.get('X-Api-Key')
    
    message_data = {
        "status": "triggered",
        "origin": "power_automate_ms_list"
    }
    
    if not request_api_key or request_api_key != API_KEY:
        return ({"message": "No autorizado: Clave API incorrecta o ausente"}, 401)

    if request_json:
        message_data.update(request_json)
    
    try:
        # 2. Publicar en Pub/Sub
        data_bytes = json.dumps(message_data).encode("utf-8")
        future = publisher.publish(topic_path, data=data_bytes)
        future.result() 
        print("Enviado correctamente")
        return ({"message": "Evento recibido y encolado"}, 200)
    
    except Exception as e:
        print(f"Error: {e}")
        return ({"message": "Error interno al encolar"}, 500)