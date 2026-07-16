# update-data-ms-list

Pipeline serverless en GCP, compuesto por dos Cloud Functions, que sincroniza listas de Microsoft SharePoint (vía Microsoft Graph API) hacia tablas de BigQuery de forma asíncrona a través de Pub/Sub.

## Arquitectura / Flujo de datos

```
Power Automate (o cualquier disparador externo)
        │  HTTP POST + header X-Api-Key
        ▼
Cloud Function "orquestador" (orquestador/main.py)
        │  publica mensaje en Pub/Sub
        ▼
   Tópico de Pub/Sub
        │  CloudEvent
        ▼
Cloud Function "start" (main.py)  ← función principal de este proyecto
        │  Microsoft Graph API (MSAL client credentials)
        ▼
   Lista de SharePoint
        │  pandas: limpieza + mapeo de columnas
        ▼
   Tabla de BigQuery (WRITE_TRUNCATE + autodetect)
```

El disparador de la función principal (`start`) es un **CloudEvent de Pub/Sub**, no HTTP directo. El mensaje publicado debe traer, como mínimo, la clave `lista_nombre` en su body (JSON), que determina qué lista de SharePoint se sincroniza y a qué tabla de BigQuery se carga. La función `orquestador` es la única con endpoint HTTP público (protegido por API key) y actúa solo como puente entre el disparador externo y el tópico de Pub/Sub.

## Estructura del proyecto

| Archivo | Responsabilidad |
|---|---|
| `main.py` | Punto de entrada (`start`) de la función principal. Decodifica el mensaje de Pub/Sub, identifica la lista solicitada (`lista_nombre`) y orquesta la extracción + carga. |
| `functions.py` | Lógica de negocio: `clean_df` (extrae y limpia el DataFrame según el mapeo de columnas) y `load_bq` (carga el DataFrame a BigQuery). |
| `sharepoint_service.py` | Cliente de Microsoft Graph API: obtiene ítems de una lista de SharePoint paginando resultados, y utilidades para resolver Site ID / descargar archivos. |
| `config.py` | Carga de credenciales (Secret Manager + variables de entorno) y helpers de autenticación (MSAL) contra Microsoft Graph. |
| `requirements.txt` | Dependencias de la función principal. |
| `orquestador/main.py` | Punto de entrada (`orquestador`) de la función HTTP. Valida el header `X-Api-Key` y republica el body recibido como mensaje en el tópico de Pub/Sub. |
| `orquestador/requirements.txt` | Dependencias de la función `orquestador`. |

## Variables de entorno

### Función principal (`start`)

| Variable | Requerida | Descripción |
|---|---|---|
| `TENANT_ID` | Sí* | Tenant ID de Azure AD. |
| `CLIENT_ID` | Sí* | Client ID de la App Registration con permisos sobre Microsoft Graph. |
| `CLIENT_SECRET` | Sí* | Secret de la App Registration. |
| `SITE_HOST` | No | Dominio del tenant SharePoint (ej. `tuempresa.sharepoint.com`). Default: `yourtenant.sharepoint.com`. |
| `SITE_PATH` | No | Path del sitio SharePoint (ej. `/sites/mi-sitio`). Default: `/sites/your-site-name`. |

\* Si no se definen como variables de entorno, `config.py` intenta obtenerlas desde Secret Manager (`sharepoint_oauth_login`) en el proyecto configurado en `config.py`.

Además, dentro de `main.py`, cada bloque `if Ms_list_name == "..."` define en código (no en variables de entorno) el `SITE_ID`, `LIST_ID`, `project_id`, `dataset_id`, `table_name` y `column_mapping` específicos de esa lista — reemplaza los valores placeholder por los reales de tu tenant.

### Función `orquestador`

| Variable | Requerida | Descripción |
|---|---|---|
| `PROJECT_ID` | Sí | ID del proyecto GCP donde vive el tópico de Pub/Sub. |
| `TOPIC_ID` | Sí | Nombre del tópico de Pub/Sub al que se republica el mensaje. |
| `API_KEY` | Sí | Clave que debe enviarse en el header `X-Api-Key` para autorizar la petición HTTP. |

## Permisos necesarios

- **Azure AD / Microsoft Graph**: la App Registration necesita un permiso de tipo *Application* (no delegado) sobre Microsoft Graph — `Sites.Read.All` (acceso a todos los sitios) o `Sites.Selected` (acceso solo a los sitios que un admin autorice explícitamente por sitio, vía `Grant-PnPAzureADAppSitePermission` o el SharePoint Admin Center). El permiso debe tener el consentimiento de un administrador del tenant.
- **GCP**: la cuenta de servicio de la función necesita permisos de lectura sobre Secret Manager (`secretAccessor`) y de escritura sobre el/los dataset(s) de BigQuery destino (`bigquery.dataEditor` o similar).

## Formato esperado del mensaje Pub/Sub

```json
{
  "lista_nombre": "establecimientos_org"
}
```

`lista_nombre` debe coincidir con una de las claves manejadas en `main.py` (actualmente `"establecimientos_org"` y `"origen_compromisos"`). Cualquier otro valor, o su ausencia, termina en un error controlado sin cargar datos.

## Cómo agregar una nueva lista de SharePoint

1. En `main.py`, agrega un nuevo bloque `if Ms_list_name == "nombre_nueva_lista":` con su `SITE_ID`, `LIST_ID`, `project_id`, `dataset_id`, `table_name` y `column_mapping` (mapeo de nombre de columna en SharePoint → nombre de columna en BigQuery).
2. Verifica que el `CLIENT_ID` tenga acceso otorgado al sitio de SharePoint correspondiente (ver sección de permisos).
3. Publica un mensaje en el tópico de Pub/Sub con `{"lista_nombre": "nombre_nueva_lista"}` para probar.

## Despliegue

### Función principal (`start`)

```bash
gcloud functions deploy update-data-ms-list \
  --gen2 \
  --runtime=python313 \
  --region=us-central1 \
  --source=. \
  --entry-point=start \
  --trigger-topic=TU_TOPICO_PUBSUB \
  --set-env-vars=TENANT_ID=...,CLIENT_ID=...,CLIENT_SECRET=...,SITE_HOST=...,SITE_PATH=...
```

### Función `orquestador`

```bash
gcloud functions deploy orquestador \
  --gen2 \
  --runtime=python313 \
  --region=us-central1 \
  --source=orquestador \
  --entry-point=orquestador \
  --trigger-http \
  --allow-unauthenticated \
  --set-env-vars=PROJECT_ID=...,TOPIC_ID=TU_TOPICO_PUBSUB,API_KEY=...
```

`--allow-unauthenticated` es necesario porque la autorización la maneja la propia función vía `X-Api-Key`, no IAM; evalúa si tu caso de uso requiere en su lugar autenticación IAM (`--no-allow-unauthenticated` + invoker autorizado) para una capa extra de seguridad.

Ajusta región, runtime y el nombre del tópico a tu entorno en ambos despliegues.

## Estado actual / limitaciones conocidas

- El manejo de errores dentro de `start` no vuelve a lanzar la excepción (`raise`) tras loguearla, por lo que un fallo real no dispara reintento automático del mensaje de Pub/Sub.
- Las columnas se castean a `str` sin normalizar previamente los valores nulos, por lo que los valores faltantes pueden llegar a BigQuery como el texto literal `"nan"` en vez de `NULL`.
- La configuración de cada lista (`SITE_ID`, `LIST_ID`, `project_id`, etc.) está hardcodeada dentro de `main.py` en vez de centralizada en un solo lugar.
- La validación del `X-Api-Key` en `orquestador/main.py` usa una comparación `!=` estándar (no de tiempo constante), lo que en teoría es susceptible a ataques de timing.
