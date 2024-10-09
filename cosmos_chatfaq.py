import sys
import pandas as pd
from azure.cosmos import CosmosClient


import pytz
from datetime import datetime

def convert_to_utc_plus_8(timestamp):
    timestamp = datetime.utcfromtimestamp(timestamp)
    timestamp = timestamp.replace(tzinfo=pytz.UTC).astimezone(pytz.timezone('Asia/Taipei'))
    return timestamp.replace(tzinfo=None)


def read_cosmosDB(start_ts, end_ts):
    url = "https://aocc-cosmosdb.documents.azure.com:443"
    key = "w8La4vFtkLYrDhCRoLsnsN64fPEnlQSqwby9UPj8fgPQnDadnym7T8YDGhDNJai4wKaOmh5cR2d1ACDb5ASlwA=="

    client = CosmosClient(url, credential=key, consistency_level='Session')

    database_name = "aocc-ai-assistant"
    container_name = "chatfaq"

    database = client.get_database_client(database_name)
    container = database.get_container_client(container_name)

    # 開始讀的內容
    query = f"SELECT * FROM c WHERE c.chat_create_date >= {start_ts} and c.chat_create_date < {end_ts}"
    # query = f"SELECT c.id FROM c WHERE NOT CONTAINS(c.session_id, 'test') AND c.chat_create_date < 1727971200"
    results = container.query_items(query, enable_cross_partition_query=True)
    items = [item for item in results]
    
    # if df.empty:
    #     raise Exception(f'chatfaq start_ts = {start_ts} and end_ts = {end_ts} data is empty')
    return items


def chaek_data():
    # 111
    return 0


def data_process(chatfaq_ls):
    
    chatfaq = []
    for chat in chatfaq_ls:
        chatfaq.append({
            "cus_id": chat.get("cus_id", None),
            "user_input": chat.get("user_input", None),
            "session_id": chat.get("session_id", ""),
            "chat_id": chat.get("chat_id", ""),
            "site": chat.get("site", ""),
            "system_code": chat.get("system_code", ""),
            "chat_create_date_ts": chat.get("chat_create_date", 0),
            "chat_create_date": convert_to_utc_plus_8(chat.get("chat_create_date", 0)),
            "kb_list": chat.get("kb_list", []),
            "product_line_mkt": chat.get("extract", {}).get("product_scope", []),
            "product_line_csc": chat.get("extract", {}).get("bot_scope_chat", None),
            "complaint_level": chat.get("user_info", {}).get("Complaint Level", ""),
            "intent_type1": chat.get("extract", {}).get("type1", ""),
            "intent_type2": chat.get("extract", {}).get("type2", ""),
            "intent_source": chat.get("extract", {}).get("intent_source", None),
            "intent_similarity": chat.get("extract", {}).get("intent_similarity", None),
            "faq_similarity": chat.get("extract", {}).get("faq_similarity", None),
            "request_series": chat.get("extract", {}).get("request_series", []),
            "policy_violation": chat.get("extract", {}).get("policy_violation", False),
            "user_question_english": chat.get("extract", {}).get("user_question_english", None),
            "merge_user_input": chat.get("extract", {}).get("merge_user_input", None), 
            "switchboard_replay_date_ts": chat.get("_ts", 0),
            "switchboard_replay_date": convert_to_utc_plus_8(chat.get("_ts", 0)),
            "chat_like_flag": chat.get("chat_like_flag", None),

        })

    df = pd.DataFrame(chatfaq)

    df = df[~df['session_id'].str.lower().str.contains('test')]
    return df

    
# 檢查必給的欄位有沒有都有值
# ..
def chatfaq(start_ts, end_ts):
    ls = read_cosmosDB(start_ts, end_ts)
    df = data_process(ls)
    return df




if __name__ == '__main__':
    start_ts= 1727107200 # 2024/9/24
    end_ts = 1727193600 # 2024/9/25
    df = chatfaq(start_ts, end_ts)
    print(df.head())
