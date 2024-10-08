# -*- coding: utf-8 -*-
"""
Created on Fri Sep 13 14:02:24 2024

@author: Gina Wang

"""

import sys
# # sys.path.append("D:/Scheduled_Task/Genio Service")
# import os
# import json
import pandas as pd
import numpy as np
from pandas.io.json import json_normalize
from azure.cosmos import CosmosClient
# from azure.identity import DefaultAzureCredential
# from datetime import datetime, timedelta
import pytz
from google.cloud import bigquery
from google.oauth2 import service_account
# from openpyxl import Workbook
# from openpyxl.styles import PatternFill
# from openpyxl.utils import get_column_letter
# import pymssql
from datetime import datetime, timedelta
import warnings
warnings.filterwarnings("ignore")

from column_list import column_list
from column_list import bq_schema


timestamp = lambda : datetime.now().strftime("%Y-%m-%d %H:%M:%S")
logfile = 'D:/Scheduled_Task/AI Assistant Dashboard/aia_log.txt'

# mail_path = 'D:/Scheduled_Task/Genio Service/mail/' # mail

# ## send mail
# import importlib.util
# spec = importlib.util.spec_from_file_location("sendMail", mail_path+"Mail.py")
# Mail = importlib.util.module_from_spec(spec)
# spec.loader.exec_module(Mail)
# mail_content = {'TASK':'Genio Service(CosmosDB)', 'SERVER':'172.22.37.31'}
# with open(mail_path+'mail_list.txt', 'r') as f:
# 	ml = f.readlines()
# mail_list = [m.strip() for m in ml if not m.startswith('#')]



def fwrite(filename, msg):
    with open(filename, 'a', encoding='utf-8') as fp:
        fp.write(msg)
        
# 將給定的時間轉換成timestamp
def local_to_utc_timestamp(days_ago, timezone="Asia/Taipei"):
    local_tz = pytz.timezone(timezone)
    local_time = datetime.now(local_tz) - timedelta(days=days_ago)
    local_time = local_time.replace(hour=0, minute=0, second=0, microsecond=0)
    utc_time = local_time.astimezone(pytz.utc)
    return int(utc_time.timestamp())

# 將log內的timestamp轉乘時間格式
def unixtime_convert(timestamp):
    try:
        timestamp = datetime.utcfromtimestamp(timestamp)
        timestamp = timestamp.replace(tzinfo=pytz.UTC).astimezone(pytz.timezone('Asia/Taipei'))
        return timestamp.replace(tzinfo=None)
    except OSError:
        return pd.NaT
    except ValueError:
        return pd.NaT

def gcp_key():
    key_path = "./customer-360-320303-33fa0c1e123a.json"
    credentials = service_account.Credentials.from_service_account_file(
        key_path,
        scopes=["https://www.googleapis.com/auth/cloud-platform"],)

    client = bigquery.Client(
        credentials=credentials,
        project=credentials.project_id,)   
    return client

def read_cosmosDB_chatfaq(n_days = 1):
    try:
        # 讀 cosmosDB的資訊
        url = "https://aocc-cosmosdb.documents.azure.com:443"
        key = "w8La4vFtkLYrDhCRoLsnsN64fPEnlQSqwby9UPj8fgPQnDadnym7T8YDGhDNJai4wKaOmh5cR2d1ACDb5ASlwA=="
    
        client = CosmosClient(url, credential=key, consistency_level='Session')
    
        database_name = "aocc-ai-assistant"
        container_name = "chatfaq"
    
        database = client.get_database_client(database_name)
        container = database.get_container_client(container_name)
    
        # 開始讀的內容
        query = "SELECT * FROM c WHERE c.chat_create_date >= %s and c.chat_create_date < %s"%(local_to_utc_timestamp(n_days), local_to_utc_timestamp(-1))
        # query = "SELECT * FROM c"
        results = container.query_items(query, enable_cross_partition_query=True)
        items = [item for item in results]
            
        df = pd.DataFrame(items)
        
        if df.empty:
            raise Exception('data is empty')
            
        return df
        
    
    except Exception as e:
        fwrite(logfile, '[%s] Read CosmosDB Error: %s' %(timestamp(), str(e)+'\n'))
        # mail_content['MESSAGE'] = '[Read CosmosDB Error]:' + str(e)
        # Mail.SendMail(mail_list, mail_content)
        sys.exit()
        
        
        
def process_data(df):
    try:
        ### 資料處理 ####
        # 解開extract的巢狀結構
        extract_df = json_normalize(df['extract'], sep='_').add_prefix('extract_')
        df = pd.concat([df, extract_df], axis=1)
        df.drop(columns=['extract'], inplace=True)
        
        # 解開user_info的巢狀結構
        user_info_df = json_normalize(df['user_info'], sep='_').add_prefix('user_info_')
        df = pd.concat([df, user_info_df], axis=1)
        df.drop(columns=['user_info'], inplace=True)
        
        # 欄位備份
        df['chat_create_date_ts'] = df['chat_create_date']
        df['_ts_ts'] = df['_ts']
        
        # 給的timestamp 轉換成UTC+8
        df['chat_create_date'] = df['chat_create_date'].apply(unixtime_convert)
        df['_ts'] = df['_ts'].apply(unixtime_convert)
        
        # 處理kb_list
        df['kb_list'] = df['kb_list'].apply(lambda x: ','.join(map(str, x)) if isinstance(x, list) else ('' if pd.isnull(x) else x))
        # aia 沒有這個機制
        # df['specific_kb_list'] = df['specific_kb_list'].apply(lambda x: ','.join(map(str, x)) if isinstance(x, list) else ('' if pd.isnull(x) else x))
        
        # 資料型態轉換
        string_columns = df.select_dtypes(include=['object']).columns
        for column in string_columns:
            df[column] = df[column].astype(str)
            df[column] = df[column].replace(['NaN', 'none', 'null', 'nan', 'None', ''], None)
        
        df[['extract_kb_similarity_to_agent']] = df[['extract_kb_similarity_to_agent']].astype(bool)
        df[['extract_live_support']] = df[['extract_live_support']].astype(bool)
        df[['extract_service_to_agent']] = df[['extract_service_to_agent']].astype(bool)
        df[['extract_complaint_to_agent']] = df[['extract_complaint_to_agent']].astype(bool)
        # 如果keep_log存在化  讓她是bool的資料格式 如果不存在 放成空值
        df['keep_log'] = df['keep_log'].astype(bool) if 'keep_log' in df else None

        # 欄位有空格會出問題
        df = df.rename(columns=lambda x: x.replace(' ', '_'))
        df=df.rename(columns = {'extract_function_args_connectivity':'extract_function_args_connectivity_'})
        
        # # 因為新舊欄位做的處理
        # if 'extract_KB_similarity_to_agent' in df:
        #     df['extract_kb_similarity_to_agent'].fillna(df['extract_KB_similarity_to_agent'], inplace=True)
        #     df= df.drop('extract_KB_similarity_to_agent',axis=1)
        # if 'user_info_brand' in df:
        #     df['user_info_our_brand'].fillna(df['user_info_brand'], inplace=True)
        #     df= df.drop('user_info_brand',axis=1)
        
        # # uk => gb
        # df['site'] = np.where(df['site']=='uk', 'gb', df['site'])
        

        # # 只有程式有錯誤才會有 error message的欄位 沒有的話補上去
        # if 'error_message' not in df:
        #     df['error_message'] = None
        # # 這兩個欄位曾經存在過 後來刪掉了
        # if 'extract_intent_support_response_info_ragas_score_faithfulness' not in df:
        #     df['extract_intent_support_response_info_ragas_score_faithfulness'] = None
        # if 'extract_intent_support_response_info_ragas_score_answer_relevancy' not in df:
        #     df['extract_intent_support_response_info_ragas_score_answer_relevancy'] = None
        
        return df
        
    except Exception as e:
        fwrite(logfile, '[%s] Date Processing Error: %s' %(timestamp(), str(e)+'\n'))
        # mail_content['MESSAGE'] = '[Date Processing Error]:' + str(e)
        # Mail.SendMail(mail_list, mail_content)
        sys.exit()

def insert_data(df, column_list, gcp_site = 'us_online'):
    try:
        for col in column_list:
            if col not in df.columns:
                df[col] = np.nan
        df_new = df[column_list].copy()
        table_id = f"customer-360-320303.{gcp_site}.aia_chatfaq_log_online"
        job_config = bigquery.LoadJobConfig(schema=bq_schema,
            # write_disposition="WRITE_TRUNCATE",)
            write_disposition="WRITE_APPEND",)
        
        # WRITE_TRUNCATE（預設值）：table在 清空寫入
        # WRITE_APPEND：table在 往後寫入
        # WRITE_EMPTY：table在 不做事、table不在 寫入
        client = gcp_key()
        job = client.load_table_from_dataframe(
            df_new, table_id, job_config=job_config
        )
    except Exception as e:
        fwrite(logfile, '[%s] Write GCP Error(insert_data %s): %s' %(timestamp(), gcp_site, str(e)+'\n'))
        # mail_content['MESSAGE'] = '[Write GCP Error]:' + str(e)
        # Mail.SendMail(mail_list, mail_content)
        sys.exit()

def delete_data(n_days, gcp_site = 'us_online'):
    # 差量更新
    try:
        sql = """
        delete from `customer-360-320303.%s.aia_chatfaq_log_online`
        where date(chat_create_date) >= current_date('+0800')-%s
        """%(gcp_site, n_days)
        client = gcp_key()
        client.query(sql)
    except Exception as e:
        fwrite(logfile, '[%s] Data Update in GCP Error(delete_data): %s' %(timestamp(), str(e)+'\n'))
        mail_content['MESSAGE'] = '[Delete Data in GCP Error Error]:' + str(e)
        Mail.SendMail(mail_list, mail_content)
        sys.exit()


def ver1():
    fwrite(logfile, '--------Start: %s----------- \n'%(timestamp()))
    n_days = 3
    df = read_cosmosDB_chatfaq(n_days)
    df = process_data(df)
    delete_data(n_days = n_days)
    insert_data(df, column_list)
    fwrite(logfile, '--------Success(n = %s): %s----------- \n'%(n_days, timestamp()))

if '__main__' == __name__:
    ver1()


# # 檢查資料是否有異常(part1) -----------------------------------------------

# def check_data_type1(df):
#     # -------- type1 ------------------------------------------- 
#     try:
#         type1_list = ['Technical Support','Tech support without KB','Repair Service','Warranty and Policy',
#                       'Common Service','Pre-sale','Member','Live Support','Only Chat', 
#                       'only-chat']  # 這個是 GPT Reply 錯誤的句子 寫入bq 但不加入dashboard的處理
        
#         # df[~df['extract_type1'].isin(type1_list)].shape[0]
#         df_temp = df.copy()
#         df_temp = df_temp[['session_id', 'chat_create_date', 'chat_id', 'site', 'extract_type1']]
#         df_temp = df_temp[~df_temp['session_id'].str.startswith('Dev')]
#         df_temp = df_temp[~df_temp['session_id'].str.startswith('Test')]
#         df_temp = df_temp[~df_temp['session_id'].str.startswith('Road_Test')]
        
#         df_temp = df_temp[~df_temp['extract_type1'].isin(type1_list)]
#         df_m = df_temp.to_markdown(index=False)
        
#         if df_temp[~df_temp['extract_type1'].isin(type1_list)].shape[0] != 0:
#             raise Exception('"extract_type1" refers to the appearance of a pre-defined data type.')
    
#     except Exception as e:
#         fwrite(logfile, '[%s] Date Contains Error: %s' %(timestamp(), str(e)+'\n'))
#         fwrite(logfile, str(df_m) + '\n')
#         mail_content['MESSAGE'] = '[Date Contains Error]:' + str(e)
#         Mail.SendMail(mail_list, mail_content)

# def check_data_type2(df):
#     # -------- type2 -------------------------------------------
#     try:
#         type2_list = ['technical-support','tech-support-without-kb','inquire-service-location','inquire-repair-status',
#                       'apply-for-repair-service-online','maintenance-consultation','repair-quotation','repair-complaint',
#                       'inquire-product-warranty-period','product-warranty-policy','update-product-warranty-date',
#                       'introducing-purchasing-extended-warranty','how-to-find-model-name',
#                       'how-to-find-product-serial-number','download-software','document','security-advisories',
#                       'purchasing-asus-product','asus-premium-membership','promotional-activity-consultation',
#                       'order-service','personal-information','product-registration','asus-membership-points',
#                       'escalation-to-live-support','specification-consultation','complaint-intent','danger-incidents',
#                       'theft-reporting','live-support','only-chat']
        
        
#         df = df[['session_id', 'chat_create_date', 'chat_id', 'site', 'extract_type2']]
#         df = df[~df['extract_type2'].isin(type2_list)]
#         df_m = df.to_markdown(index=False)
        
#         # df[~df['extract_type2'].isin(type2_list)].shape[0]
        
#         if df[~df['extract_type2'].isin(type2_list)].shape[0] != 0:
#             raise Exception('"extract_type2" refers to appearance of a pre-defined data type.')
        
#     except Exception as e:
#         fwrite(logfile, '[%s] Date Contains Error: %s' %(timestamp(), str(e)+'\n'))
#         fwrite(logfile, str(df_m) + '\n')
#         mail_content['MESSAGE'] = '[Date Contains Error]:' + str(e)
#         Mail.SendMail(mail_list, mail_content)


# def check_data_original_botscope(df, menu_df):
#     df_temp = df.copy()
    
#     try:
#         df_temp = df_temp[['session_id', 'chat_create_date', 'chat_id', 'site', 'bot_scope']]
#         df_temp = df_temp[df_temp['session_id'].str.match(r'[A-Za-z]+_\d{4}_\d+$')]
#         df_temp['bot_scope_lower'] = df_temp['bot_scope'].str.lower()
#         df_temp = df_temp[~df_temp['session_id'].str.startswith('Dev')]
#         df_temp = df_temp[~df_temp['session_id'].str.startswith('Test')]
#         df_temp = df_temp[~df_temp['session_id'].str.startswith('Road_Test')]
#         df_temp = df_temp[df_temp['bot_scope'] != 'repair']  # 2024/8/6 木風說 repair & warranty 這兩個是接受的bot_scope
#         df_temp = df_temp[df_temp['bot_scope'] != 'warranty']
#         df_temp_merge = pd.merge(df_temp, menu_df, left_on=('site', 'bot_scope_lower'), right_on = ('country', 'bot_name'), how = 'left')

#         df_temp = df_temp_merge[df_temp_merge['country'].isnull()]
#         df_m = df_temp.copy().to_markdown(index=False)
#         df_m2 = df_temp.copy()[['session_id', 'bot_scope']].to_markdown(index=False)
        
#         if len(df_temp_merge[df_temp_merge['country'].isnull()]) != 0:
#             raise Exception('"bot_scope" refers to appearance of a pre-defined data type.')
            
#     except Exception as e:
#         fwrite(logfile, '[%s] Date Contains Error: %s' %(timestamp(), str(e) + '\n'))
#         fwrite(logfile, str(df_m) + '\n')
#         mail_content['MESSAGE'] = '[Date Contains Error]:' + str(e) + str(df_m2)
#         Mail.SendMail(mail_list, mail_content)


# def check_data_extra_botscope(df, menu_df):
#     # -------- extract_bot_scope_chat -------------------------------------------
#     df_temp = df.copy()
#     try:    
#         df_temp = df_temp[['session_id', 'chat_create_date', 'chat_id', 'site', 'extract_bot_scope_chat']]
#         df_temp = df_temp[~df_temp['session_id'].str.startswith('Dev')]
#         df_temp = df_temp[~df_temp['session_id'].str.startswith('Test')]
#         df_temp = df_temp[~df_temp['session_id'].str.startswith('Road_Test')]
#         # df_temp = df_temp[df_temp['extract_bot_scope_chat']!='']
#         df_temp = df_temp[~df_temp['extract_bot_scope_chat'].isnull()]
#         df_temp_merge = pd.merge(df_temp, menu_df, left_on=('site', 'extract_bot_scope_chat'), right_on = ('country', 'bot_name'), how = 'left')
        
#         df_temp = df_temp_merge[df_temp_merge['country'].isnull()]
#         df_m = df_temp.to_markdown(index=False)
#         # len(df_temp_merge[df_temp_merge['country'].isnull()])
        
#         if len(df_temp_merge[df_temp_merge['country'].isnull()]) != 0:
#             raise Exception('"extract_bot_scope_chat" refers to appearance of a pre-defined data type.')
#     except Exception as e:
#         fwrite(logfile, '[%s] Date Contains Error: %s' %(timestamp(), str(e)+'\n'))
#         fwrite(logfile, str(df_m) + '\n')
#         mail_content['MESSAGE'] = '[Date Contains Error]:' + str(e) +str(df_m)
#         Mail.SendMail(mail_list, mail_content) 


# def check_data_botscope(df):
#     # -------- bot scope -------------------------------------------
#     df = df[~df['session_id'].str.startswith('Dev')]
#     df = df[~df['session_id'].str.startswith('Test')]
#     df = df[~df['session_id'].str.startswith('Road_Test')]

#     menu_df = product_type_mapping()
    
#     country_list = menu_df['country'].unique().tolist()
    
#     try:
#         if df[~df['site'].isin(country_list)].shape[0] != 0:
#             df_m = df[~df['site'].isin(country_list)][['site']]
#             raise Exception('"country" refers to appearance of a pre-defined data type.')
    
#     except Exception as e:
#         fwrite(logfile, '[%s] Date Contains Error(check_data_botscope): %s' %(timestamp(), str(e)+'\n'))
#         fwrite(logfile, str(df_m) + '\n')
#         mail_content['MESSAGE'] = '[Date Contains Error]:' + str(e)
#         Mail.SendMail(mail_list, mail_content)
    
#     check_data_original_botscope(df, menu_df)
#     check_data_extra_botscope(df, menu_df)
    
    


# def check_data_diff_cusid(df):
#     # -------- 同一個session有不同的cus_id ------------------------------
#     try:
#         df_temp = df.copy()
#         df_temp = df_temp[['session_id', 'chat_create_date', 'chat_id', 'cus_id']]
        
#         df_temp = df_temp[(df_temp['chat_id'].str.len() <= 3) & (df_temp['cus_id'] != '')]
        
#         df_temp = df_temp.groupby(['session_id', 'cus_id']).filter(lambda x:len(x)>=2)
#         df_m = df_temp.to_markdown(index=False)
        
#         # df_temp.groupby(['session_id', 'cus_id']).filter(lambda x:len(x)>=2)
        
#         if len(df_temp.groupby(['session_id', 'cus_id']).filter(lambda x:len(x)>=2)) != 0:
#             raise Exception('difference cus_id in the same session_id')
    
#     except Exception as e:
#         fwrite(logfile, '[%s] Date Contains Error(check_data_diff_cusid): %s' %(timestamp(), str(e)+'\n'))
#         fwrite(logfile, str(df_m) + '\n')
#         mail_content['MESSAGE'] = '[Date Contains Error]:' + str(e)
#         Mail.SendMail(mail_list, mail_content)


# def check_new_col(df, column_list):
#     # -------- 有沒有其他沒有列到的欄位 --------------------------------
#     try:
#         # [col for col in df.columns if col not in column_list]
#         column_list_only_for_aia = ['hit_info'] # 2024/8/15 因為geion的input要對齊aia 會有一些欄位是aia要用 但genio永遠是空值 這些欄位會排除檢查 也不會放到gcp中
#         column_list_only_for_aia.extend(column_list)
#         if len([col for col in df.columns if col not in column_list_only_for_aia]):
#             raise Exception('New column(s) have appeared.')
#     except Exception as e:
#         str_ = str([col for col in df.columns if col not in column_list])
#         fwrite(logfile, '[%s] Date Columns Error(check_new_col): %s' %(timestamp(), str(e)+'\n'))
#         fwrite(logfile, str_ + '\n')
#         mail_content['MESSAGE'] = '[Date Columns Error]:' + str(e) + str_
#         Mail.SendMail(mail_list, mail_content)
        
#      # # =============================================================================
    # # all columns check
    # column_names = df_new.columns.tolist()
    # column_data_types = df_new.dtypes.tolist()
    
#     # # new column check 
#     # column_names = [col for col in df.columns if col not in column_list]
#     # column_data_types = df[column_names].dtypes.tolist()
    
#     # # step1 ingco table add new column
#     # # ------ GCP CODE ------
#     #     # ALTER TABLE `customer-360-320303.us_online.csc_chatbot_log_online`
#     #     # ADD COLUMN system_code STRING,
#     #     # ADD COLUMN status STRING,
    
#     # 所有欄位列表
#     # for column in column_names:
#     #     print(f'"{column}"', end=', \n')
    
#     # print("   ")
#     # print("---------------------------------------------")
    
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
    #     elif data_type == 'float64':
    #         data_type_gcp = 'FLOAT'
    #     else :
    #         data_type_gcp = 'wrongggggggggggggggggggggg'+'('+str(data_type)+')'
    #     print(f'bigquery.SchemaField("{column}", "{data_type_gcp}"), ')
    
#     # # =============================================================================


# def delete_data(n_days, gcp_site):
#     # 差量更新
#     try:
#         sql = """
#         delete from `customer-360-320303.%s.csc_chatbot_log_online`
#         where date(chat_create_date) >= current_date('+0800')-%s
#         """%(gcp_site, n_days)
#         client = gcp_key()
#         client.query(sql)
#     except Exception as e:
#         fwrite(logfile, '[%s] Data Update in GCP Error(delete_data): %s' %(timestamp(), str(e)+'\n'))
#         mail_content['MESSAGE'] = '[Delete Data in GCP Error Error]:' + str(e)
#         Mail.SendMail(mail_list, mail_content)
#         sys.exit()



# def insert_data(df, column_list, gcp_site):
#     try:
#         df_new = df[column_list].copy()
#         table_id = f"customer-360-320303.{gcp_site}.csc_chatbot_log_online"
#         job_config = bigquery.LoadJobConfig(schema=[
#             bigquery.SchemaField("cus_id", "STRING"), 
#             bigquery.SchemaField("user_input", "STRING"), 
#             bigquery.SchemaField("session_id", "STRING"), 
#             bigquery.SchemaField("chat_id", "STRING"), 
#             bigquery.SchemaField("site", "STRING"), 
#             bigquery.SchemaField("bot", "STRING"), 
#             bigquery.SchemaField("bot_scope", "STRING"), 
#             bigquery.SchemaField("keep_log", "BOOLEAN"), 
#             bigquery.SchemaField("session_date", "INTEGER"), 
#             bigquery.SchemaField("chat_create_date", "DATETIME"), 
#             bigquery.SchemaField("chat_create_date_ts", "INTEGER"), 
#             bigquery.SchemaField("chat_like_flag", "FLOAT"), 
#             bigquery.SchemaField("id", "STRING"), 
#             bigquery.SchemaField("_rid", "STRING"), 
#             bigquery.SchemaField("_self", "STRING"), 
#             bigquery.SchemaField("_etag", "STRING"), 
#             bigquery.SchemaField("_attachments", "STRING"), 
#             bigquery.SchemaField("_ts", "DATETIME"), 
#             bigquery.SchemaField("_ts_ts", "INTEGER"), 
#             bigquery.SchemaField("kb_list", "STRING"), 
#             bigquery.SchemaField("specific_kb_list", "STRING"), 
#             bigquery.SchemaField("extract_user_question_english", "STRING"), 
#             bigquery.SchemaField("extract_bot_scope_chat", "STRING"), 
#             bigquery.SchemaField("extract_type1", "STRING"), 
#             bigquery.SchemaField("extract_type2", "STRING"), 
#             bigquery.SchemaField("extract_request_api", "STRING"), 
#             bigquery.SchemaField("extract_search_info", "STRING"), 
#             bigquery.SchemaField("extract_live_support", "BOOLEAN"), 
#             bigquery.SchemaField("extract_complaint_level", "STRING"), 
#             bigquery.SchemaField("extract_service_to_agent", "BOOLEAN"), 
#             bigquery.SchemaField("extract_complaint_to_agent", "BOOLEAN"), 
#             bigquery.SchemaField("extract_kb_similarity_to_agent", "BOOLEAN"), 
#             bigquery.SchemaField("extract_show_gpt", "BOOLEAN"), 
#             bigquery.SchemaField("extract_faq_ver", "STRING"), 
#             bigquery.SchemaField("extract_intent_source", "STRING"), 
#             bigquery.SchemaField("extract_intent_similarity", "FLOAT"), 
#             bigquery.SchemaField("extract_faq_similarity", "FLOAT"), 
#             bigquery.SchemaField("user_info_location", "STRING"), 
#             bigquery.SchemaField("user_info_Main_product_category", "STRING"), 
#             bigquery.SchemaField("user_info_Sub_product_category", "STRING"), 
#             bigquery.SchemaField("user_info_issue", "STRING"), 
#             bigquery.SchemaField("user_info_rmano", "STRING"), 
#             bigquery.SchemaField("user_info_sn", "STRING"), 
#             bigquery.SchemaField("user_info_Complaint_Level", "STRING"), 
#             bigquery.SchemaField("user_info_our_brand", "STRING"), 
#             bigquery.SchemaField("user_info_other_brand", "STRING"), 
#             bigquery.SchemaField("user_info_product_name", "STRING"), 
#             # the fellowing is new column add in 2024/6/14
#             bigquery.SchemaField("system_code", "STRING"), 
#             bigquery.SchemaField("status", "STRING"), 
#             bigquery.SchemaField("extract_product_scope", "STRING"), 
#             bigquery.SchemaField("extract_request_series", "STRING"), 
#             bigquery.SchemaField("extract_ask_flag", "STRING"), 
#             bigquery.SchemaField("extract_ask_content", "STRING"), 
#             bigquery.SchemaField("extract_user_model", "STRING"), 
#             bigquery.SchemaField("extract_intent_support_rag_response", "STRING"), 
#             bigquery.SchemaField("extract_intent_support_rag_content_content", "STRING"), 
#             bigquery.SchemaField("extract_intent_support_rag_content_title", "STRING"), 
#             bigquery.SchemaField("extract_intent_support_rag_content_link", "STRING"), 
#             bigquery.SchemaField("extract_intent_support_relative_questions", "STRING"), 
#             bigquery.SchemaField("extract_intent_support_response_info_response_source", "STRING"), 
#             bigquery.SchemaField("extract_intent_support_response_info_top1_hint_similarity", "FLOAT"), 
#             bigquery.SchemaField("extract_intent_support_response_info_exec_time", "FLOAT"), 
#             bigquery.SchemaField("extract_intent_support_response_info_ragas_score_faithfulness", "FLOAT"), 
#             bigquery.SchemaField("extract_intent_support_response_info_ragas_score_answer_relevancy", "FLOAT"), 
#             bigquery.SchemaField("extract_intent_product_rag_response", "STRING"), 
#             bigquery.SchemaField("extract_intent_product_recommend_product", "STRING"), 
#             bigquery.SchemaField("extract_intent_product_latest_product", "STRING"), 
#             bigquery.SchemaField("extract_intent_product_trending", "STRING"), 
#             bigquery.SchemaField("extract_intent_product_most_purchased", "STRING"), 
#             bigquery.SchemaField("user_info_user_budget", "STRING"), 
#             bigquery.SchemaField("user_info_product_spec_keywords", "STRING"), 
#             # the fellowing is new column add in 2024/6/17
#             bigquery.SchemaField("error_message", "STRING"), 
#             # the fellowing is new column add in 2024/6/25
#             bigquery.SchemaField("extract_intent_support_response_info_top1_kb", "FLOAT"), 
#             bigquery.SchemaField("extract_intent_support_response_info_ragas_score_rag_bool_gpt", "STRING"), 
#             ],
#             # write_disposition="WRITE_TRUNCATE",)
#             write_disposition="WRITE_APPEND",)
        
#         # WRITE_TRUNCATE（預設值）：table在 清空寫入
#         # WRITE_APPEND：table在 往後寫入
#         # WRITE_EMPTY：table在 不做事、table不在 寫入
#         client = gcp_key()
#         job = client.load_table_from_dataframe(
#             df_new, table_id, job_config=job_config
#         )
#     except Exception as e:
#         fwrite(logfile, '[%s] Write GCP Error(insert_data %s): %s' %(timestamp(), gcp_site, str(e)+'\n'))
#         mail_content['MESSAGE'] = '[Write GCP Error]:' + str(e)
#         Mail.SendMail(mail_list, mail_content)
#         sys.exit()

# def update_gcp(df, n_days):
#     column_list = ["cus_id", "user_input", "session_id", "chat_id", "site", "bot", "bot_scope", "keep_log", 
#                  "session_date", "chat_create_date", "chat_create_date_ts", "chat_like_flag", "id", "_rid", "_self", "_etag", 
#                  "_attachments", "_ts", "_ts_ts", "kb_list", "specific_kb_list", "extract_user_question_english", "extract_bot_scope_chat", 
#                  "extract_type1", "extract_type2", "extract_request_api", "extract_search_info", "extract_live_support", 
#                  "extract_complaint_level", "extract_service_to_agent", "extract_complaint_to_agent", 
#                  "extract_kb_similarity_to_agent", "extract_show_gpt", "extract_faq_ver", "extract_intent_source", 
#                  "extract_intent_similarity", "extract_faq_similarity", "user_info_location", 
#                  "user_info_Main_product_category", "user_info_Sub_product_category", "user_info_issue", 
#                  "user_info_rmano", "user_info_sn", "user_info_Complaint_Level", "user_info_our_brand", 
#                  "user_info_other_brand", "user_info_product_name", 
#                  "system_code","status","extract_product_scope","extract_request_series","extract_ask_flag",
#                  "extract_ask_content","extract_user_model","extract_intent_support_rag_response",
#                  "extract_intent_support_rag_content_content","extract_intent_support_rag_content_title",
#                  "extract_intent_support_rag_content_link","extract_intent_support_relative_questions",
#                  "extract_intent_support_response_info_response_source",
#                  "extract_intent_support_response_info_top1_hint_similarity",
#                  "extract_intent_support_response_info_exec_time",
#                  "extract_intent_support_response_info_ragas_score_faithfulness",
#                  "extract_intent_support_response_info_ragas_score_answer_relevancy",
#                  "extract_intent_product_rag_response","extract_intent_product_recommend_product",
#                  "extract_intent_product_latest_product","extract_intent_product_trending",
#                  "extract_intent_product_most_purchased","user_info_user_budget","user_info_product_spec_keywords", "error_message", 
#                  "extract_intent_support_response_info_top1_kb", "extract_intent_support_response_info_ragas_score_rag_bool_gpt"]
#     df_center = from_gcp_site_def()
    
#     df_new = pd.merge(df, df_center, left_on = 'site', right_on = 'country_id', how = 'left')
    
#     df_new_us = df_new[df_new['gcp_sites']=='US'].iloc[:, :-2]
#     df_new_eu = df_new[df_new['gcp_sites']=='EU'].iloc[:, :-2]
    
#     df_new_na = str(df_new[df_new['gcp_sites'].isna()]['site'].unique())
    
#     # 在 "country" refers to appearance of a pre-defined data type. 已經有做國家檢查了 這裡就不在檢查一次了 2024/7/2
#     # try:
#     #     if(df_new.shape[0] != df_new_us.shape[0]+df_new_eu.shape[0]):
#     #         raise Exception('There exists country not in `gcp_datacenter_allocation`')
            
#     # except Exception as e:
#     #     fwrite(logfile, '[%s] Write GCP Error(update_gcp): %s (cointry list = %s)' %(timestamp(), str(e), df_new_na+'\n'))
#     #     mail_content['MESSAGE'] = '[Write GCP Error]:' + str(e) + df_new_na
#     #     Mail.SendMail(mail_list, mail_content)
    
#     try:
#         check_new_col(df, column_list)
#         delete_data(n_days, gcp_site = 'us_online')
#         insert_data(df_new_us, column_list, gcp_site = 'us_online')
#         delete_data(n_days, gcp_site = 'eu_online')
#         insert_data(df_new_eu, column_list, gcp_site = 'eu_online')
#     except Exception as e:
#         fwrite(logfile, '[%s] Write GCP Error(update_gcp): %s' %(timestamp(), str(e)+'\n'))
#         mail_content['MESSAGE'] = '[Write GCP Error]:' + str(e)
#         Mail.SendMail(mail_list, mail_content)
#         sys.exit()
        
# def check_data_session():
#     # 檢查資料是否有異常(part2)
#     # ------------- 檢查是否有重複的SESSION_ID --------------
#     try:
#         sql_us = """
#         select session_id as `id`, 'session' as `type`
#         from `customer-360-320303.us_online.csc_chatbot_log_online`
#         where chat_create_date >= '2023-10-7' AND REGEXP_contains(session_id, r'^[A-Za-z]+_\d{4}_\d+$') = TRUE
#         group by session_id
#         having count(distinct session_date) >= 2
        
#         union all
        
#         select concat(session_id, '-', chat_id) as `id`, 'chat' as `type`
#         from `customer-360-320303.us_online.csc_chatbot_log_online`
#         where chat_create_date >= '2023-10-7' AND REGEXP_contains(session_id, r'^[A-Za-z]+_\d{4}_\d+$') = TRUE
#         group by session_id, chat_id
#         having count(1) >= 2
#         """
#         client = gcp_key()
#         df_p_us = client.query(sql_us).to_dataframe()
        
        
#         if len(df_p_us) != 0:
#             df_m_us = df_p_us.to_markdown(index=False)
#             raise Exception('Repeated sessions')
            
#     except Exception as e:
#         fwrite(logfile, '[%s] Date Contains Error(check_data_session us): %s' %(timestamp(), str(e)+'\n'))
#         fwrite(logfile, str(df_m_us) + '\n')
#         mail_content['MESSAGE'] = '[Data Update in GCP Error Error]:' + str(e)
#         Mail.SendMail(mail_list, mail_content)
    
#     try:
#         sql_eu = """
#         select session_id as `id`, 'session' as `type`
#         from `customer-360-320303.eu_online.csc_chatbot_log_online`
#         where chat_create_date >= '2023-10-7' AND REGEXP_contains(session_id, r'^[A-Za-z]+_\d{4}_\d+$') = TRUE
#         group by session_id
#         having count(distinct session_date) >= 2
        
#         union all
        
#         select concat(session_id, '-', chat_id) as `id`, 'chat' as `type`
#         from `customer-360-320303.eu_online.csc_chatbot_log_online`
#         where chat_create_date >= '2023-10-7' AND REGEXP_contains(session_id, r'^[A-Za-z]+_\d{4}_\d+$') = TRUE
#         group by session_id, chat_id
#         having count(1) >= 2
#         """
#         client = gcp_key()
#         df_p_eu = client.query(sql_eu).to_dataframe()
        
        
#         if len(df_p_eu) != 0:
#             df_m_eu = df_p_eu.to_markdown(index=False)
#             raise Exception('Repeated sessions')
            
#     except Exception as e:
#         fwrite(logfile, '[%s] Date Contains Error(check_data_session eu): %s' %(timestamp(), str(e)+'\n'))
#         fwrite(logfile, str(df_m_eu) + '\n')
#         mail_content['MESSAGE'] = '[Data Update in GCP Error Error]:' + str(e)
#         Mail.SendMail(mail_list, mail_content)

# # markdown_representation = df_p.to_markdown(index=False)

# def from_cosmosDB(n_days):
#     # n_days = 1
#     df = read_cosmosDB(n_days)
#     df = process_data(df)
#     check_data_type1(df)
#     check_data_type2(df)
#     check_data_botscope(df)
#     update_gcp(df, n_days)
#     fwrite(logfile, '-----------(from CosmosDB)Susses! %s insert: %s --------------- \n' %(timestamp(), df.shape[0]))
#     check_data_session()
#     return df


# if __name__ == '__main__':
#     df = from_cosmosDB(1)
#     print(df.head())
    
    
    

