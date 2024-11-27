from azure.cosmos import CosmosClient, exceptions, PartitionKey
import pandas as pd
import json
from datetime import datetime, timedelta
import time
import pytz
from pandas import json_normalize


# upload to BigQuery
from google.oauth2 import service_account
from google.cloud import bigquery
import os

# for Logging
import logging
import traceback
from pathlib import Path, PurePath, PureWindowsPath

# for sending email
import send_mail
import win32com.client
import smtplib


os.chdir(r'D:\Scheduled_Task\AI Assistant Dashboard')

# Configure logging ###############################################
log_filepath = Path(os.getcwd()).joinpath('_Log')
log_filename = 'aia_renderlog_test_' +  datetime.now().strftime('%Y%m%d%H.log')
log_fullpath = str(log_filepath) + '\\' + log_filename
logging.basicConfig(
    filename=log_fullpath,
    level=logging.INFO,
    format='%(asctime)s %(levelname)s: %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
)

# set error email content  ###############################################
subject = '[Error!] AIA- aia_renderlog_test' + ' Job Exec Error'
error_text = '[Error!] AIA- aia_renderlog_test' + ' Job Exec Error'
#send_from = 'TP-IOTFS-V02@asus.com'
send_from = 'server_notice@asus.com'
send_to = 'Jasmine_Sun@asus.com'

# GCP Credential
def credential_gcp():
    key_path = r"./customer-360-320303-33fa0c1e123a.json"
    credentials = service_account.Credentials.from_service_account_file(
        key_path,
        scopes=["https://www.googleapis.com/auth/cloud-platform"],)

    client = bigquery.Client(
        credentials=credentials,
        project=credentials.project_id,)   
    return client
 
def convert_to_utc_plus_8(timestamp):
    timestamp = datetime.utcfromtimestamp(timestamp)
    timestamp = timestamp.replace(tzinfo=pytz.UTC).astimezone(pytz.timezone('Asia/Taipei'))
    return timestamp.replace(tzinfo=None)

def local_to_utc_timestamp(days_ago, timezone="Asia/Taipei"):
    local_tz = pytz.timezone(timezone)
    local_time = datetime.now(local_tz) - timedelta(days=days_ago)
    local_time = local_time.replace(hour=0, minute=0, second=0, microsecond=0)
    utc_time = local_time.astimezone(pytz.utc)
    return int(utc_time.timestamp())

def extract_cosmosDB(client, database_name, container_name):
    #timestamp_24_hours_ago = int(time.time()) - 24 * 3600
    #query = f'SELECT * FROM c WHERE c._ts >= {timestamp_24_hours_ago}'
    query = f'SELECT * FROM c'

    # Get database and container clients
    database = client.get_database_client(database_name)
    container = database.get_container_client(container_name)

    # Execute the query
    results = container.query_items(query, enable_cross_partition_query=True)
    
    # Convert the results to a list
    items = [item for item in results]
    
    # Convert the list to a JSON string (optional, for debugging or saving)
    output = json.dumps(items, indent=True)
    
    # Convert the list to a DataFrame
    df = pd.DataFrame(items)
    
    return df

# main #############################

def exreact_rendelog_jasmine():
    try:
        # CosmosDB
        url = 'https://aocc-cosmosdb.documents.azure.com:443/' 
        key = 'w8La4vFtkLYrDhCRoLsnsN64fPEnlQSqwby9UPj8fgPQnDadnym7T8YDGhDNJai4wKaOmh5cR2d1ACDb5ASlwA=='

        database_name = 'aocc-ai-assistant'

        client = CosmosClient(
            url, 
            credential=key, 
            consistency_level='Session'
            )

        # renderLog
        dfr_renderLog = extract_cosmosDB(client, database_name, 'renderLog')
        logging.info(f'extract rendelog {len(dfr_renderLog)}')
        
        history_df = json_normalize(dfr_renderLog['history']).add_prefix('history_')
        dfr1 = pd.concat([dfr_renderLog, history_df], axis=1)

        history_cols = [col for col in dfr1.columns if col.startswith('history_')]

        long_format_df = dfr1.melt(id_vars=[col for col in dfr1.columns if col not in history_cols],
                                value_vars=history_cols,
                                var_name='history_type',
                                value_name='history_value')

        extract_df = json_normalize(long_format_df['history_value']).add_prefix('extract_')
        df2 = pd.concat([long_format_df, extract_df], axis=1)
        df2 = df2[['id', 'systemCode', 'websiteCode', 'sessionId', '_ts', 'extract_status', 'extract_message', 'extract_chatId',
            'extract_chatTime', 'extract_userInput', 'extract_mergeUserInput',
            'extract_systemCode', 'extract_conversationType',
            'extract_returnChatType', 'extract_returnChatType2',
            'extract_returnTrigger', 'extract_chatLikeFlag', 'extract_redirectUrl',
            'extract_isClose', 'extract_complaintLevel', 'extract_renderTime']]

        df2['date_time'] = df2['_ts'].apply(convert_to_utc_plus_8)
        df2['extract_chatTime'] = df2['extract_chatTime'].fillna(0)
        df2['chattime'] = df2['extract_chatTime'].astype(int).apply(convert_to_utc_plus_8)

        df22 = df2[~df2['extract_chatId'].isnull()].reset_index()

        # BigQuery
        client_bq = credential_gcp()

        project_id = 'customer-360-320303'
        dataset_id = 'us_dev'
        table_id = 'aia_cosmosdb_renderLog_test'

        table_ref = f"{project_id}.{dataset_id}.{table_id}"

        job_config = bigquery.LoadJobConfig(
            write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE  # Replaces table contents
        )

        job = client_bq.load_table_from_dataframe(df22, table_ref, job_config=job_config)
        job.result()
        logging.info(f'successfully update to GCP.\n')

    except Exception as e:
        error_message = f'{str(e)}\n'
        error_message += f'{traceback.format_exc()}'
        logging.error(f'{error_message} + \n')
        try:
            # --------------- Email Message---------------
            send_mail.send_mail(send_from, send_to, subject, error_text, log_fullpath, log_filename)
        except smtplib.SMTPException:
            logging.info('Error: unable to send email. \n\n')

exreact_rendelog_jasmine()
