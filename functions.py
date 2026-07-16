import pandas as pd
from google.cloud import bigquery
from sharepoint_service import get_file_from_sharing_link, download_file_to_dataframe, get_list_items_to_dataframe



def clean_df(list_name:str,SITE_ID:str,LIST_ID:str,column_mapping: dict[str, str] ):

    df = get_list_items_to_dataframe(SITE_ID,LIST_ID)

    if df is None or df.empty:
        raise ValueError(f"Error en el archivo MS {list_name}: el DF se encuentra vacío")

    if not column_mapping :
        raise ValueError(f"Error en el archivo MS {list_name}: el diccionario de columnas está vacío")

    df_clean = df.copy()
    df_clean = df_clean.dropna(axis=1, how="all")


    df_clean = df_clean.rename(columns=column_mapping )
    columnas_esperadas = list(column_mapping.values())
    columnas_finales = [col for col in df_clean.columns if col in columnas_esperadas]
    df_clean = df_clean[columnas_finales]

    df_clean = df_clean.astype(str)

    return df_clean




def load_bq (project_id : str, dataset_id:str, table_name:str, df_load : pd.DataFrame):

    if any(not parametro_bq for parametro_bq in (project_id, dataset_id, table_name)):
        raise ValueError("Error en la carga de parámetros BQ: una o más variables están vacías")

    if df_load is None or df_load.empty:
        raise ValueError("El DataFrame se encuentra vacío")


    bq_query = bigquery.Client()

    full_id = f"{project_id}.{dataset_id}.{table_name}"
    job_config = bigquery.LoadJobConfig(
        write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
        autodetect=True,
    )
    print(f"Cargando dataset en {full_id}...")
    load_job = bq_query.load_table_from_dataframe(
        df_load, full_id, job_config=job_config
    )

    load_job.result() # Espera a que termine el trabajo de inserción
    print(f"ÉXITO: {full_id} cargado correctamente ({len(df_load)} filas).")
