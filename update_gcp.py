from google.cloud import bigquery
from google.oauth2 import service_account
import traceback # for error handling
import pandas as pd

'''
資料表用renderlog 為主表往後串接
沒有不會變動的時間單位 只有這筆資料最後更新時間
所以更新方式 是 每天跑前{3}天86400的資料
更新到 aia_cosmos_data_daily 內
使用gcp的code 在py上操作
把 aia_cosmos_data_daily 內出現的的session_id 
在 aia_cosmos_data 刪掉
在根據 site 分eu us 
insret 進 aia_cosmos_data_daily insert, aia_cosmos_data

- us site -----
us_output_tableau.aia_cosmos_data
us_dev.aia_cosmos_data_daily
- eu site -----
eu_dev.aia_cosmos_data
eu_dev.aia_cosmos_data_daily

'''

def gcp_key():
    key_path = "./customer-360-320303-33fa0c1e123a.json"
    credentials = service_account.Credentials.from_service_account_file(
        key_path,
        scopes=["https://www.googleapis.com/auth/cloud-platform"],)

    client = bigquery.Client(
        credentials=credentials,
        project=credentials.project_id,)   
    return client


# # =============================================================================
# column_names = df.columns.tolist()
# column_data_types = df.dtypes.tolist()
   
# # # 所有欄位列表
# for column in column_names:
#     print(f'"{column}"', end=', ')
   
# print("   ")
# print("---------------------------------------------")
   
# # 所需要的欄位
# for column, data_type in zip(column_names, column_data_types):
#     if data_type == 'object':
#         data_type_gcp = 'STRING'
#     elif data_type == 'bool':
#         data_type_gcp = 'BOOLEAN'
#     elif data_type == 'datetime64[ns]':
#         data_type_gcp = 'DATETIME'
#     elif data_type == 'int64':
#         data_type_gcp = 'INTEGER'
#     elif data_type == 'int32':
#         data_type_gcp = 'INTEGER'
#     elif data_type == 'float64':
#         data_type_gcp = 'FLOAT'
#     else :
#         data_type_gcp = 'wrongggggggggggggggggggggg'+'('+str(data_type)+')'
#     print(f'bigquery.SchemaField("{column}", "{data_type_gcp}"), ')
   
# # =============================================================================


def from_gcp_site_def_tmp():
    client = gcp_key()
    sql = """
    select distinct gcp_sites, lower(country_id) as country_id
    from `customer-360-320303.us_source_sqldb.gcp_datacenter_allocation`
    where country_id is not null
    """
    df = client.query(sql).to_dataframe()
    df_extra = pd.DataFrame(
        {
            'gcp_sites':['EU', 'EU', 'US'], 
            'country_id':['latin', 'global', '']})
    df = pd.concat([df, df_extra], axis=0)
    return(df)



def truncate_data(gcp_site):
    sql = f"""
TRUNCATE TABLE `customer-360-320303.{gcp_site}.aia_cosmos_data_daily`
"""
    try:
        client = gcp_key()
        query_job = client.query(sql)
        result = query_job.result()
    except Exception as e:
        # tb = traceback.format_exc()
        raise Exception(f'GCP truncate_data Error: {str(e)}')
    finally:
        client.close()


def insert_data(df, gcp_site):
    table_id = f"customer-360-320303.{gcp_site}.aia_cosmos_data_daily"
    job_config = bigquery.LoadJobConfig(schema=[
        bigquery.SchemaField("session_date", "DATETIME"), 
        bigquery.SchemaField("session_id", "STRING"), 
        bigquery.SchemaField("chat_id", "STRING"), 
        bigquery.SchemaField("site", "STRING"), 
        bigquery.SchemaField("chat_order", "INTEGER"), 
        bigquery.SchemaField("system_code", "STRING"), 
        bigquery.SchemaField("chat_time", "DATETIME"),
        bigquery.SchemaField("conversation_type", "INTEGER"), 
        bigquery.SchemaField("cus_id", "STRING"), 
        bigquery.SchemaField("user_input", "STRING"), 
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
        bigquery.SchemaField("greeting_hint_clicks", "BOOLEAN"), 
        bigquery.SchemaField("hint_clicks_intent", "STRING"), 
        bigquery.SchemaField("more_rec_clicks", "BOOLEAN"),
        bigquery.SchemaField("chat_like_flag", "FLOAT"), 
        bigquery.SchemaField("switchboard_replay_date", "DATETIME"), 
        bigquery.SchemaField("switchboard_replay_date_ts", "INTEGER"), 
        bigquery.SchemaField("feedback_chat_rating", "FLOAT"), 
        bigquery.SchemaField("feedback_chat_message", "STRING"), 
        bigquery.SchemaField("feedback_chat_type_list", "STRING"), 
        bigquery.SchemaField("feedback_rating", "FLOAT"), 
        bigquery.SchemaField("feedback_message_session", "STRING"), 
        bigquery.SchemaField("feedback_message", "STRING"), 
        bigquery.SchemaField("show_live_support_window", "BOOLEAN"), 
        bigquery.SchemaField("show_select_product_window", "BOOLEAN"), 
        bigquery.SchemaField("submit_select_product", "BOOLEAN"), 
        bigquery.SchemaField("first_response_time", "FLOAT"), 
    ],
        write_disposition="WRITE_APPEND",)
    
    try:
        client = gcp_key()
        job = client.load_table_from_dataframe(
            df, table_id, job_config=job_config
        )
        job.result() # 確保job順利跑完
    except Exception as e:
        tb = traceback.format_exc()
        raise Exception(f'GCP insert_data Error: {str(e)}, details: {tb}')
    finally:
        client.close()

    
def delete_data(from_site, to_site):
    sql = f"""
DELETE FROM `customer-360-320303.{to_site}.aia_cosmos_data`
WHERE session_id IN (
  SELECT DISTINCT session_id
  FROM `customer-360-320303.{from_site}.aia_cosmos_data_daily`
)
    """
    try:
        client = gcp_key()
        query_job = client.query(sql)
        result = query_job.result()
    except Exception as e:
        tb = traceback.format_exc()
        raise Exception(f'GCP delete_data Error: {str(e)}, details: {tb}')
    finally:
        client.close()

def insert_into_data(from_site, to_site):
    sql = f"""
INSERT INTO `customer-360-320303.{to_site}.aia_cosmos_data`
SELECT *, current_datetime('+08:00') as last_update
FROM `customer-360-320303.{from_site}.aia_cosmos_data_daily`
    """
    try:
        client = gcp_key()
        query_job = client.query(sql)
        result = query_job.result()
    except Exception as e:
        tb = traceback.format_exc()
        raise Exception(f'GCP insert_into_data Error: {str(e)}, details: {tb}')
    finally:
        client.close()

def update_gcp(df):
    # truncate _daily table => 
    # insert _daily table => 
    # delete talbe where session_id in _daily table => 
    # insert into table

    gpc_mapping = from_gcp_site_def_tmp()
    bef_leng = len(df)
    df = df.merge(gpc_mapping, how='left', left_on='site', right_on='country_id')
    aft_leng = len(df)

    if bef_leng != aft_leng:
        raise Exception(f'site mapping error: before = {bef_leng}, after = {aft_leng}')
    
    if df['gcp_sites'].isnull().sum() > 0:
        site_tmp = df[df['gcp_sites'].isnull()]['site'].unique()
        raise Exception(f'site mapping error: cannot find site in gcp_sites, site = {str(site_tmp)}')
    
    df_us = df[df['gcp_sites']=='US']
    df_us = df_us.drop(columns = ['gcp_sites', 'country_id'])
    df_eu = df[df['gcp_sites']=='EU']
    df_eu = df_eu.drop(columns = ['gcp_sites', 'country_id'])
    
    ## us site  
    if df_us.shape[0] > 0:
        truncate_data(gcp_site = 'us_dev')
        insert_data(df = df_us, gcp_site = 'us_dev')
        delete_data(from_site = 'us_dev', to_site = 'us_output_tableau')
        insert_into_data(from_site = 'us_dev', to_site = 'us_output_tableau')
    ## eu site
    if df_eu.shape[0] > 0:
        truncate_data(gcp_site = 'eu_dev')
        insert_data(df = df_eu, gcp_site = 'eu_dev')
        delete_data(from_site = 'eu_dev', to_site = 'eu_dev')
        insert_into_data(from_site = 'eu_dev', to_site = 'eu_dev')