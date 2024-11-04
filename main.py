from cosmos_chatfaq import chatfaq
from cosmos_chatlog import chatlog
from cosmos_chatreview import chatreview
from cosmos_renderlog import renderlog
from word_cloud import word_cloud_prcoess
import pandas as pd
import numpy as np
from datetime import datetime, timezone, timedelta

from google.cloud import bigquery
from google.oauth2 import service_account

import sys 
import traceback # for error handling

from time import strftime, localtime
timestamp = lambda : strftime("%Y-%m-%d %H:%M:%S", localtime())

# mail
mail_path = 'D:/Scheduled_Task/AI Assistant Dashboard/mail/' # mail
import importlib.util
spec = importlib.util.spec_from_file_location("sendMail", mail_path+"Mail.py")
Mail = importlib.util.module_from_spec(spec)
spec.loader.exec_module(Mail)
mail_content = {'TASK':'AIA Dashboard', 'SERVER':'172.22.37.31'}
with open(mail_path+'mail_list.txt', 'r') as f:
	ml = f.readlines()
mail_list = [m.strip() for m in ml if not m.startswith('#')]

# log
logfile = 'D:/Scheduled_Task/AI Assistant Dashboard/aia_log.txt'
def fwrite(filename, msg):
    print(msg)
    with open(filename, 'a', encoding='utf-8') as fp:
        fp.write(msg)


def gcp_key():
    key_path = "./customer-360-320303-33fa0c1e123a.json"
    credentials = service_account.Credentials.from_service_account_file(
        key_path,
        scopes=["https://www.googleapis.com/auth/cloud-platform"],)

    client = bigquery.Client(
        credentials=credentials,
        project=credentials.project_id,)   
    return client


def get_ts():
    # Create a timezone for UTC+8
    utc_plus_8 = timezone(timedelta(hours=8))
    # Get the current date and set the time to 0:00 (midnight) with the UTC+8 timezone
    midnight_today_utc8 = datetime.now(utc_plus_8).replace(hour=0, minute=0, second=0, microsecond=0)
    # Convert to a 10-digit timestamp
    timestamp_10_digits_utc8 = int(midnight_today_utc8.timestamp())
    return timestamp_10_digits_utc8

def query_last_day_data(n_days, gcp_site = 'us_output_tableau'):
    n_days_ = n_days+1
    sql = """
    select 
        session_date as session_date_pre, 
        chat_create_date, 
        session_id, 
        chat_id, 
        chat_order as chat_order_pre
    from `customer-360-320303.%s.aia_cosmos_data`
    where date(session_date) >= current_date('+0800')-%s
    """%(gcp_site, n_days_)
    client = gcp_key()
    df_gcp = client.query(sql).to_dataframe()
    return df_gcp


def data_preprocessing(end_ts = get_ts(), n_days = 3):
    # Load data
    start_ts = end_ts - n_days * 86400
    cosmos_chatfaq = chatfaq(start_ts, end_ts)
    cosmos_chatlog = chatlog(start_ts, end_ts)
    cosmos_chatreview = chatreview(start_ts, end_ts)
    cosmos_renderlog = renderlog(start_ts, end_ts)
    
    # chat_id 可以直接對的資料
    df = pd.merge(cosmos_chatfaq, cosmos_chatlog, on='chat_id', how='left')
    df = pd.merge(df, cosmos_renderlog, on='chat_id', how='left')

    # chat_id 不能直接對的資料  chatreview
    cosmos_chatreview_chatid_notna = cosmos_chatreview.copy()[cosmos_chatreview['chat_id'].notna()]
    df = pd.merge(df, cosmos_chatreview_chatid_notna, on='chat_id', how='left')
    cosmos_chatreview_chatid_isna = cosmos_chatreview.copy()[cosmos_chatreview['chat_id'].isna()]
    cosmos_chatreview_chatid_isna = cosmos_chatreview_chatid_isna[['feedback_message_session', 'feedback_rating', 'chat_review_id']]
    cosmos_chatreview_chatid_isna = cosmos_chatreview_chatid_isna.rename(columns={'feedback_message_session':'session_id_', 
                                                                                  'feedback_rating':'rating', 
                                                                                  'chat_review_id':'id_'})
    df = pd.merge(df, cosmos_chatreview_chatid_isna, left_on='session_id', right_on = 'session_id_', how='left')
    df['feedback_message_session'] = np.where(df['session_id_'].notna(), df['session_id_'], df['feedback_message_session'])
    df['feedback_rating'] = np.where(df['rating'].notna(), df['rating'], df['feedback_rating'])
    df['chat_review_id'] = np.where(df['id_'].notna(), df['id_'], df['chat_review_id'])
    df = df.drop(columns = ['session_id_', 'rating', 'id_'])

    # 需要多撈前一天資料處理跨天的問題 (chat_order, session_date)
    df_gcp = query_last_day_data(n_days = n_days, gcp_site = 'us_output_tableau')
    df_gcp['label'] = 'gcp'
    df_new = df.copy()[['chat_create_date', 'session_id', 'chat_id', ]]
    df_new['session_date_pre'] = None
    df_new['chat_order_pre'] = None
    df_new['label'] = 'new'
    df_gcp = df_gcp[~df_gcp['chat_id'].isin(df_new['chat_id'])]
    df_new = pd.concat([df_new, df_gcp], axis=0)
    df_new = df_new.sort_values(by=['session_id', 'chat_create_date'])
    df_new['chat_order'] = df_new.groupby('session_id').cumcount() + 1
    df_new['session_date'] = df_new.groupby('session_id')['chat_create_date'].transform('min')
    
    df_tmp = df_new.copy()[df_new['label'] == 'gcp']
    df_tmp = df_tmp[(df_tmp['session_date_pre'] != df_tmp['session_date']) | 
                    (df_tmp['chat_order_pre'] != df_tmp['chat_order'])]
    if not df_tmp.empty:
        print('Warning: chat_order or session_date is not correct')
    
    df_new = df_new.copy()[df_new['label'] == 'new']
    df_new = df_new[['session_date', 'chat_id', 'chat_order']]

    df = pd.merge(df, df_new, on=['chat_id'], how='left')


    # hint_clicks_intent   
    # renderLog.history.conversationType = 2(hint_clicks_intent_pre = true) 
    # 條件下 前一句的 chatfaq.extract.intent_type2(intent_type2)
    df_ = df.copy()[['session_id', 'chat_order', 'intent_type2']].rename(columns={'intent_type2': 'intent_type2_pre'})
    df_['chat_order'] = df_['chat_order'] - 1
    df = pd.merge(df, df_, on=['session_id', 'chat_order'], how='left')  
    df['hint_clicks_intent'] = df.apply(lambda row: row['intent_type2_pre'] if row['hint_clicks_intent_pre'] == True else None, axis=1) #
    df = df.drop(columns = ['intent_type2_pre', 'hint_clicks_intent_pre'])


    # 文字雲
    df = word_cloud_prcoess(df)

    # 清除查資料用的id
    df = df.drop(columns = ['renderlog_id', 'chat_review_id'])

    # 所有欄位
    df = df[["cus_id","user_input","session_id","chat_id","chat_order","site","system_code",
    "session_date","chat_create_date_ts","chat_create_date","kb_list","product_line_mkt",
    "product_line_csc","complaint_level","intent_type1","intent_type2","intent_source",
    "intent_similarity","faq_similarity","request_series","policy_violation",
    "user_question_english","user_question_english_list","merge_user_input",
    "conversation_type","greeting_hint_clicks","hint_clicks_intent","chat_like_flag",
    "switchboard_replay_date","switchboard_replay_date_ts","feedback_chat_rating", #
    "feedback_chat_message","feedback_chat_type_list","feedback_rating",
    "feedback_message_session","show_live_support_window","show_select_product_window",
    "submit_select_product","first_response_time",
    ]]
    df['show_live_support_window'] = df['show_live_support_window'].astype(bool)
    df['show_select_product_window'] = df['show_select_product_window'].astype(bool)
    df['feedback_rating'] = df['feedback_rating'].astype(float)
    
    # list to string
    df['kb_list'] = df['kb_list'].apply(lambda x: ','.join(map(str, x)) if isinstance(x, list) else ('' if pd.isnull(x) else x))
    df['product_line_mkt'] = df['product_line_mkt'].apply(lambda x: ','.join(map(str, x)) if isinstance(x, list) else ('' if pd.isnull(x) else x))
    df['request_series'] = df['request_series'].apply(lambda x: ','.join(map(str, x)) if isinstance(x, list) else ('' if pd.isnull(x) else x))
    df['feedback_chat_type_list'] = df['feedback_chat_type_list'].apply(lambda x: ','.join(map(str, x)) if isinstance(x, list) else ('' if pd.isnull(x) else x))

    return df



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


def insert_data(df, gcp_site = 'us_output_tableau'):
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

    
def delete_data(n_days, gcp_site = 'us_output_tableau'):
    sql = """
    delete from `customer-360-320303.%s.aia_cosmos_data`
    where date(chat_create_date) >= current_date('+0800')-%s
    """%(gcp_site, n_days)
    client = gcp_key()
    client.query(sql)


def main():
    fwrite(logfile, '-------')
    n_days_ = 3
    txt_ = f'Start data preprocessing... n_days = {n_days_}'
    fwrite(logfile, '>>>> [%s] %s' %(timestamp(), txt_+'\n'))
    try:
        df = data_preprocessing(
            end_ts = get_ts(),
            n_days = n_days_
        )
        txt_ = f'Data preprocessing done. len(df) = {len(df)}'
        fwrite(logfile, '>>>> [%s] %s' %(timestamp(), txt_+'\n'))

        delete_data(n_days = n_days_, gcp_site = 'us_output_tableau')
        delete_data(n_days = n_days_, gcp_site = 'eu_dev')
        txt_ = f'Data deleted.'
        fwrite(logfile, '>>>> [%s] %s' %(timestamp(), txt_+'\n'))
        
        insert_data(df = df, gcp_site = 'us_output_tableau')
        insert_data(df = df, gcp_site = 'eu_dev')
        txt_ = f'Data inserted.'
        fwrite(logfile, '>>>> [%s] %s' %(timestamp(), txt_+'\n'))
        
        mail_content['MESSAGE'] = 'DONE!'
        Mail.SendMail(mail_list, mail_content)
        return None
    except Exception as e:
        fwrite(logfile, '[%s] Error: %s' %(timestamp(), str(e)+'\n'))
        tb = traceback.format_exc()
        fwrite(logfile, tb+'\n')
        mail_content['MESSAGE'] = '[ERROR]:' + str(e)
        Mail.SendMail(mail_list, mail_content)
        sys.exit()


if __name__ == '__main__':
    # from from_cosmosDB_v3 import ver1
    # ver1()   # 舊版本 更新: aia_chatfaq_log_online (cosmos的資料不處理 直接丟tableau)
    main()   # 新版本 更新: aia_cosmos_data

