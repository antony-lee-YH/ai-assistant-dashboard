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
    container_name = "agentCenterSessionLog"  # container_name = "chatfaq"

    database = client.get_database_client(database_name)
    container = database.get_container_client(container_name)

    # 開始讀的內容  # appId='aia' 才是 AI 客服機器人的資料（同一個 container 還混了 ROG 實體通路/avatar 的資料）  # chat_create_date 有些資料是毫秒(ms)、有些是秒(s)，兩種區間都要查
    query = f"""
    SELECT * FROM c
    WHERE c.appId = 'aia'
      AND (c.chat_create_date >= {start_ts} AND c.chat_create_date < {end_ts})
    """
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
        result = chat.get("result", {}) or {}
        extract = result.get("extract", {}) or {}
        # user_info = result.get("user_info", {}) or {}
        personalization = result.get("personalization", {}) or {}

        # 舊欄位 fallback 到新欄位
        cus_id = chat.get("cusId", None) or result.get("cus_id", None)
        user_input = chat.get("userInput", None) or result.get("userInput", None)

        # complaintLevel 可能有大小寫差異，先抓新欄位，再 fallback
        complaint_level = result.get("complaintLevel", None)

        intent_type2_ = extract.get("type2", "")
        intent_type2 = 'chit-chat' if intent_type2_ == 'only-chat' else intent_type2_
        chat_create_date_ts = chat.get("chat_create_date", 0)
        chatfaq.append({
            "cus_id": cus_id,
            "user_input": user_input,
            "chat_id": chat.get("chatId", ""),
            "chat_create_date_ts": chat_create_date_ts,
            "chat_create_date": convert_to_utc_plus_8(chat_create_date_ts),
            "kb_list": result.get("kb_list", []),
            "product_line_mkt": personalization.get("product_scope", []),
            "product_line_csc": extract.get("bot_scope_chat", None),
            "complaint_level": complaint_level,
            "intent_type1": extract.get("type1", ""),
            "intent_type2": intent_type2,
            "intent_source": extract.get("intent_source", None),
            "intent_similarity": extract.get("intent_similarity", None),
            "faq_similarity": extract.get("faq_similarity", None),
            "request_series": extract.get("request_series", []),
            "policy_violation": extract.get("policy_violation", False),
            "user_question_english": extract.get("search_info", None),
            "merge_user_input": extract.get("merge_input", None),
            "switchboard_replay_date_ts": chat.get("_ts", 0),
            "switchboard_replay_date": convert_to_utc_plus_8(chat.get("_ts", 0)) if chat.get("_ts") else None,
            # 你規格中的 chatfaq._ts <- agentCenterSessionLog._ts
            "_ts": chat.get("_ts", 0),
	        "chat_like_flag": result.get("chatLikeFlag", None),

        })

    df = pd.DataFrame(chatfaq)
    return df

def chatfaq(start_ts, end_ts):
    ls = read_cosmosDB(start_ts, end_ts)
    df = data_process(ls)
    return df




if __name__ == '__main__':
    start_ts = 1727107200  # 2024/9/24
    end_ts = 1727193600    # 2024/9/25
    df = chatfaq(start_ts, end_ts)
    print(df.head())
    
