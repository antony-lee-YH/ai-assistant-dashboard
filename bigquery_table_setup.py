from google.cloud import bigquery
from google.oauth2 import service_account
import pandas as pd

def gcp_key():
    key_path = "./customer-360-320303-33fa0c1e123a.json"
    credentials = service_account.Credentials.from_service_account_file(
        key_path,
        scopes=["https://www.googleapis.com/auth/cloud-platform"],)

    client = bigquery.Client(
        credentials=credentials,
        project=credentials.project_id,)   
    return client

def read_data(gcp_site = 'us_output_tableau'):
    client = gcp_key()
    table_id = f"customer-360-320303.{gcp_site}.aia_cosmos_data"
    df = client.query(f"SELECT * FROM {table_id}").to_dataframe()
    return df

def insert_data(df, gcp_site = 'eu_dev'):
    table_id = f"customer-360-320303.{gcp_site}.aia_cosmos_data"
    # table_id = f"customer-360-320303.{gcp_site}.aia_cosmos_data_test"
    job_config = bigquery.LoadJobConfig(schema=[
        bigquery.SchemaField("cus_id", "STRING"), 
        bigquery.SchemaField("user_input", "STRING"), 
        bigquery.SchemaField("session_id", "STRING"), 
        bigquery.SchemaField("chat_id", "STRING"), 
        bigquery.SchemaField("chat_order", "INTEGER"), 
        bigquery.SchemaField("site", "STRING"), 
        bigquery.SchemaField("system_code", "STRING"), 
        bigquery.SchemaField("session_date", "DATETIME"), 
        bigquery.SchemaField("chat_create_date_ts", "INTEGER"), 
        bigquery.SchemaField("chat_create_date", "DATETIME"), 
        bigquery.SchemaField("kb_list", "STRING"), 
        bigquery.SchemaField("product_line_mkt", "STRING"), 
        bigquery.SchemaField("product_line_csc", "STRING"), 
        bigquery.SchemaField("complaint_level", "STRING"), 
        bigquery.SchemaField("intent_type1", "STRING"), 
        bigquery.SchemaField("intent_type2", "STRING"), 
        bigquery.SchemaField("intent_source", "STRING"), 
        bigquery.SchemaField("intent_similarity", "FLOAT"), 
        bigquery.SchemaField("faq_similarity", "FLOAT"), 
        bigquery.SchemaField("request_series", "STRING"), 
        bigquery.SchemaField("policy_violation", "BOOLEAN"), 
        bigquery.SchemaField("user_question_english", "STRING"), 
        bigquery.SchemaField("user_question_english_list", "STRING"), 
        bigquery.SchemaField("merge_user_input", "STRING"), 
        bigquery.SchemaField("conversation_type", "INTEGER"), 
        bigquery.SchemaField("greeting_hint_clicks", "BOOLEAN"), 
        bigquery.SchemaField("hint_clicks_intent", "STRING"), 
        bigquery.SchemaField("chat_like_flag", "FLOAT"), 
        bigquery.SchemaField("switchboard_replay_date", "DATETIME"), 
        bigquery.SchemaField("switchboard_replay_date_ts", "INTEGER"), 
        bigquery.SchemaField("feedback_chat_rating", "FLOAT"), 
        bigquery.SchemaField("feedback_chat_message", "STRING"), 
        bigquery.SchemaField("feedback_chat_type_list", "STRING"), 
        bigquery.SchemaField("feedback_rating", "FLOAT"), 
        bigquery.SchemaField("feedback_message_session", "STRING"), 
        bigquery.SchemaField("show_live_support_window", "BOOLEAN"), 
        bigquery.SchemaField("show_select_product_window", "BOOLEAN"), 
        bigquery.SchemaField("submit_select_product", "BOOLEAN"), 
        bigquery.SchemaField("first_response_time", "FLOAT"), 
    ],
        write_disposition="WRITE_APPEND",)

    client = gcp_key()
    job = client.load_table_from_dataframe(
        df, table_id, job_config=job_config
    )


###
df = read_data(gcp_site = 'us_output_tableau')
insert_data(df, gcp_site = 'eu_dev')