import json
import base64
import functions_framework
from functions import clean_df, load_bq


# 1. Cambiamos el decorador a http y el parámetro a request
@functions_framework.cloud_event
def start(cloud_event):
    """
    Punto de entrada para la Cloud Function activada por HTTP (Para pruebas).
    """
    print("Iniciando proceso ETL desde petición HTTP...")

    try:
        #MSJ de pub/sub
        message = cloud_event.data["message"]

        if not "data" in message:
            error_msg = f"Error:\n el msj de Pub/Sub se encuentra vacio"
            return {"status": "error", "mensaje": error_msg}, 500

        #Transformacion ms Pub/Sub a Json
        payload_bytes = base64.b64decode(message["data"])
        payload_str = payload_bytes.decode("utf-8")
        payload_json = json.loads(payload_str)

        Ms_list_name = payload_json.get("list_name")

        if Ms_list_name == "list_name_1":

            SITE_ID = "11111111-1111-1111-1111-111111111111"   # Id SharePoint site
            LIST_ID = "22222222-2222-2222-2222-222222222222"   # id MS List
            project_id = "your-gcp-project-id"
            dataset_id = "your_dataset_id"
            table_name = "table_name"
            column_mapping = {
                "":"" # Choose your columns: key = name in MS List | value = new name for BigQuery
            }

            load_df = clean_df(Ms_list_name,SITE_ID,LIST_ID,column_mapping)

            load_bq(project_id, dataset_id, table_name,load_df)

            msj = f"Ms list {Ms_list_name} se ha actualizado correctamente en BigQuery "
            return {"status": "success", "mensaje": msj}, 200

        if Ms_list_name == "list_name_2":

            SITE_ID = "33333333-3333-3333-3333-333333333333"
            LIST_ID = "44444444-4444-4444-4444-444444444444"
            project_id = "your-gcp-project-id"
            dataset_id = "your_dataset_id"
            table_name = "table_name"
            column_mapping = {
                "":"" # Choose your columns: key = name in MS List | value = new name for BigQuery
            }

            load_df = clean_df(Ms_list_name,SITE_ID,LIST_ID,column_mapping)

            load_bq(project_id, dataset_id, table_name, load_df)

            msj = f"Ms list {Ms_list_name} se ha actualizado correctamente en BigQuery "
            return {"status": "success", "mensaje": msj}, 200


        error_msg = "No se ha encontrado un ms list con el nombre"
        return {"status": "error", "mensaje": error_msg}, 500

    except Exception as e:
        error_msg = f"ERROR CRÍTICO en el proceso ETL: {str(e)}"
        print(error_msg)
        # 4. Retorno HTTP obligatorio de error para evitar un fallo silencioso 500
        return {"status": "error", "mensaje": error_msg}, 500
