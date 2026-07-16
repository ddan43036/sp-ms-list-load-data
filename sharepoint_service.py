import io
import pandas as pd
import requests

from config import get_token, get_encoded_sharing_url, graph_get


def get_file_from_sharing_link(sharing_link: str):
    """
    Obtiene la información de un archivo (incluyendo su URL de descarga)
    usando un enlace de compartir de SharePoint.
    """
    print("Traduciendo enlace de SharePoint a token de Graph API...")
    # 1. Traducir el enlace de compartir
    share_token = get_encoded_sharing_url(sharing_link)

    # 2. Construir la URL de Graph API para "shares"
    # Pedimos explícitamente la URL de descarga con ?select=...
    api_url = (
        f"https://graph.microsoft.com/v1.0/shares/{share_token}/driveItem"
        "?select=id,name,@microsoft.graph.downloadUrl"
    )

    print(f"Llamando a Graph API: {api_url}")

    # 3. Obtener el token de autenticación
    token = get_token()

    print(f"token: {token}")
    print(f"api url: {api_url}")

    # 4. Llamar a Graph API para obtener la info del archivo
    try:
        file_info = graph_get(api_url, token)

        print(f"informacion: {file_info}")
        return file_info
    except requests.exceptions.HTTPError as e:
        print(f"Error al llamar a Graph API: {e}")
        print(f"Respuesta del servidor: {e.response.text}")
        return None



def download_file_to_dataframe(url: str):

    """
    Descarga un archivo desde una URL (pre-firmada) y lo carga
    directamente en un DataFrame de Pandas.

    :param url: URL de descarga (la obtenida de @microsoft.graph.downloadUrl)
    :return: pandas.DataFrame o None si falla
    """
    print(f"Iniciando descarga desde la URL...")
    try:
        response = requests.get(url)

        response.raise_for_status()  # Lanza un error si falla la descarga

        print("Descarga completa. Leyendo datos en memoria...")

        # Use io.BytesIO para tratar el contenido binario (response.content)
        # como si fuera un archivo en el disco.
        file_in_memory = io.BytesIO(response.content)

        df = pd.read_excel(
            file_in_memory # Documento que leemos con la URL
            ,sheet_name="Hoja1"    # Hoja del documento que leeremos
            ,usecols= "A:J"      # Columnas que se utilizaran (se puede utilizar formato excel ej: "A:C")
            # ,skiprows=0       # Indica cuantas filas al pricipio se desea saltar
            # ,nrows= 10000     # indica cuantas filas quieres leer

            )

        print("Archivo cargado exitosamente en DataFrame.")
        return df

    except requests.exceptions.HTTPError as e:
        print(f"Error HTTP al descargar el archivo: {e}")
        return None
    except ImportError:
        print("Error: La biblioteca 'pandas' u 'openpyxl' no está instalada.")
        print("Por favor, ejecuta: pip install pandas openpyxl")
        return None
    except Exception as e:

        print(f"Error al procesar el archivo con Pandas: {e}")
        return None


# LIST ID = "22222222-2222-2222-2222-222222222222"
# SITE ID = ""

def get_list_items_to_dataframe(site_id: str, list_id: str):
    token = get_token()

    # 1. NUEVO: Llamar a la API para obtener los nombres reales de las columnas (Display Names)
    columns_url = f"https://graph.microsoft.com/v1.0/sites/{site_id}/lists/{list_id}/columns"
    print("Obteniendo mapeo de nombres de columnas...")
    try:
        cols_data = graph_get(columns_url, token)
        # Creamos un diccionario { "field_0": "Nombre del Establecimiento", "field_1": "Región", ... }
        col_mapping = {col["name"]: col.get("displayName", col["name"]) for col in cols_data.get("value", [])}
    except Exception as e:
        print(f"Advertencia: No se pudo obtener el mapeo de columnas. Se usarán nombres internos. Error: {e}")
        col_mapping = {}

    # 2. Obtener los ítems de la lista (Igual que antes)
    all_items = []
    url = (
        f"https://graph.microsoft.com/v1.0/sites/{site_id}/lists/{list_id}/items"
        "?expand=fields&$top=200"
    )

    print(f"Llamando a Graph API para obtener ítems de lista: {list_id}")

    try:
        while url:
            data = graph_get(url, token)
            all_items.extend([item["fields"] for item in data.get("value", [])])
            url = data.get("@odata.nextLink")  # None si no hay más páginas

        print(f"Total ítems obtenidos: {len(all_items)}")
        df = pd.DataFrame(all_items)

        # 3. NUEVO: Renombrar las columnas del DataFrame usando el diccionario
        if col_mapping and not df.empty:
            df = df.rename(columns=col_mapping)

        return df

    except Exception as e:
        print(f"Error al obtener ítems de la lista: {e}")
        return None



def descubrir_site_id():
    """Util temporal: imprime el Site ID y las listas del sitio configurado en config."""
    from config import SITE_HOST, SITE_PATH
    token = get_token()

    # El path para Graph API va sin el slash inicial
    path = SITE_PATH.lstrip("/")
    url = f"https://graph.microsoft.com/v1.0/sites/{SITE_HOST}:/{path}"

    try:
        data = graph_get(url, token)
        site_id = data["id"]
        print(f"\n✓ SITE_ID: {site_id}")

        # También lista todas las listas disponibles del sitio
        listas = graph_get(
            f"https://graph.microsoft.com/v1.0/sites/{site_id}/lists", token
        )
        print("\nListas disponibles en el sitio:")
        for lista in listas.get("value", []):
            print(f"  Nombre: {lista['name']:<35} ID: {lista['id']}")

        return site_id
    except Exception as e:
        print(f"Error: {e}")
        return None
