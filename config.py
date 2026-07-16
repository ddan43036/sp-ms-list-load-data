import os
import json
import base64
import requests
from google.cloud import secretmanager
from msal import ConfidentialClientApplication


try:
    client = secretmanager.SecretManagerServiceClient()
    project_id = "your-gcp-project-id"
    secret_name = "sharepoint_oauth_login"

    name = f"projects/{project_id}/secrets/{secret_name}/versions/latest"
    response = client.access_secret_version(request={"name": name})
    secreto_str = response.payload.data.decode("UTF-8")

    try:
        secret = json.loads(secreto_str)  # intenta parsear JSON
    except json.JSONDecodeError:
            print(secreto_str)  # si no es JSON, devuelve string

except Exception as e:
    print(f"No se pudo obtener el secreto '{secret_name}': {e}")
    print(None)


TENANT_ID = os.getenv("TENANT_ID", secret.get("TENANT_ID"))
CLIENT_ID = os.getenv("CLIENT_ID", secret.get("CLIENT_ID"))
CLIENT_SECRET = os.getenv("CLIENT_SECRET", secret.get("CLIENT_SECRET"))

if not all([TENANT_ID, CLIENT_ID, CLIENT_SECRET]):
    raise RuntimeError("Faltan credenciales críticas (Tenant, Client ID o Secret)")




# --- Variables del Sitio ---
# Se usarán si llamas a funciones como get_company_code_file
SITE_HOST = os.getenv("SITE_HOST", "yourtenant.sharepoint.com")

# sp de ejemplo
SITE_PATH = os.getenv("SITE_PATH", "/sites/your-site-name")



# --- Constantes de API ---
AUTHORITY = f"https://login.microsoftonline.com/{TENANT_ID}"
SCOPE = ["https://graph.microsoft.com/.default"]

def get_token():
    return ConfidentialClientApplication(
        CLIENT_ID, CLIENT_SECRET, AUTHORITY
    ).acquire_token_for_client(SCOPE)["access_token"]

def graph_get(url, token):
    response = requests.get(url, headers={"Authorization": f"Bearer {token}"})
    response.raise_for_status()
    return response.json()

def get_encoded_sharing_url(url: str) -> str:
    """Codifica una URL de SharePoint al formato Base64 de Graph API."""
    url_bytes = url.encode("utf-8")
    b64_bytes = base64.urlsafe_b64encode(url_bytes)
    b64_string = b64_bytes.decode("utf-8").rstrip("=")
    return f"u!{b64_string}"
