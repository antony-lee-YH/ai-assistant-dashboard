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

    client = CosmosClient(url, credential=key, consistency_level="Session")

    database_name = "aocc-ai-assistant"
    container_name = "renderLog"

    database = client.get_database_client(database_name)
    container = database.get_container_client(container_name)

    # 開始讀的內容
    query = f"SELECT * FROM c WHERE c._ts >= {start_ts} and c._ts < {end_ts}"
    results = container.query_items(query, enable_cross_partition_query=True)
    renderlog_ls = [item for item in results]
    
    # if df.empty:
    #     raise Exception(f"chatfaq start_ts = {start_ts} and end_ts = {end_ts} data is empty")
    return renderlog_ls

def data_process(renderlog_ls, end_ts):
    mini_ts = 9999999999  # 紀錄這次更新資料的最小時間 提供其他的 container 找資料
    renderlog = []
    seen_chat_ids = set()
    for item in renderlog_ls:
        # 取得 history，處理可能是字典的情況
        history = item.get("history", [])
        if isinstance(history, dict):
            history = []
        
        # 確認session_date必須在2024/8/27 (1724688000)後 且 不能超過現在的時間
        if not history:  # 這個session建立了 沒有任何行為
            continue
        session_date = history[0].get("chatTime", 0)
        if (session_date <= 1724688000) | (session_date > end_ts):
            continue
        chat_order = 1
        id_ = item.get("id", "")
        session_id = item.get("sessionId", "")
        site = item.get("websiteCode", "")
        system_code = item.get("systemCode", "")
        for history_item in history:
            chat_time = history_item.get("chatTime", 9999999999)
            if chat_time < end_ts - 31*86400:  # 超過31天的資料 也不更新了
                break
            if (chat_time < mini_ts) & (chat_time > 1724688000):  # 2024/8/27 aia 上線時間
                mini_ts = chat_time

            # 如果有選擇小幫手的話 同一個chat id 會有兩筆 這個流程保證chat id 不會重複
            chat_id = history_item.get("chatId", "")
            if chat_id in seen_chat_ids:
                continue 
            seen_chat_ids.add(chat_id) #
            
            renderlog.append({
                "session_id" : session_id,
                "session_date" : convert_to_utc_plus_8(session_date),
                "chat_time" : convert_to_utc_plus_8(chat_time),
                "site" : site,
                "system_code" : system_code,
                "chat_order" : chat_order,
                "chat_id" : history_item.get("chatId", ""),
                "conversation_type" : history_item.get("conversationType", None),
                "renderlog_id" : id_,
            })
            chat_order += 1

    df = pd.DataFrame(renderlog)
    df_ = df.copy()
    df_["greeting_hint_clicks"] = df_["conversation_type"].apply(lambda x: True if x == 1 else False)
    df_["hint_clicks_intent_pre"] = df_["conversation_type"].apply(lambda x: True if x == 2 else False)
    df_["submit_select_product"] = df_["conversation_type"].apply(lambda x: True if x == 5 else False)
    df_["more_rec_clicks"] = df_["conversation_type"].apply(lambda x: True if x == 6 else False)
    return df_, mini_ts

def renderlog(start_ts, end_ts):
    ls = read_cosmosDB(start_ts, end_ts)
    df, mini_ts = data_process(ls, end_ts)
    return df, mini_ts


if __name__ == "__main__":
    start_ts= 1739289600 # 2025/2/12
    end_ts = 1739289600+86400
    df = renderlog(start_ts, end_ts)
    print(df.head())