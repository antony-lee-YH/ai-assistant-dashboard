import sys
import pandas as pd
from azure.cosmos import CosmosClient


def read_cosmosDB(start_ts, end_ts):
    start_ts_ = start_ts-86400
    end_ts_ = end_ts+86400

    url = "https://aocc-cosmosdb.documents.azure.com:443"
    key = "w8La4vFtkLYrDhCRoLsnsN64fPEnlQSqwby9UPj8fgPQnDadnym7T8YDGhDNJai4wKaOmh5cR2d1ACDb5ASlwA=="

    client = CosmosClient(url, credential=key, consistency_level="Session")

    database_name = "aocc-ai-assistant"
    container_name = "renderLog"

    database = client.get_database_client(database_name)
    container = database.get_container_client(container_name)

    # 開始讀的內容
    query = f"SELECT * FROM c WHERE c._ts >= {start_ts_} and c._ts < {end_ts_}"
    results = container.query_items(query, enable_cross_partition_query=True)
    renderlog_ls = [item for item in results]
    
    # if df.empty:
    #     raise Exception(f"chatfaq start_ts = {start_ts} and end_ts = {end_ts} data is empty")
    return renderlog_ls

def data_process(renderlog_ls):
    renderlog = []
    seen_chat_ids = set()
    for item in renderlog_ls:
        id_ = item.get("id", "")
        for history_item in item.get("history", []):

            # 如果有選擇小幫手的話 同一個chat id 會有兩筆 這個流程保證chat id 不會重複
            chat_id = history_item.get("chatId", "")
            if chat_id in seen_chat_ids:
                continue 
            seen_chat_ids.add(chat_id) #
            
            renderlog.append({
                "chat_id" : history_item.get("chatId", ""),
                "conversation_type" : history_item.get("conversationType", None),
                # "more_rec_clicks_pre" : history_item.get("returnChatType2", None),
                "renderlog_id" : id_,
            })

    df = pd.DataFrame(renderlog)
    df_ = df.copy()
    df_["greeting_hint_clicks"] = df_["conversation_type"].apply(lambda x: True if x == 1 else False)
    df_["hint_clicks_intent_pre"] = df_["conversation_type"].apply(lambda x: True if x == 2 else False)
    df_["submit_select_product"] = df_["conversation_type"].apply(lambda x: True if x == 5 else False)
    df_["more_rec_clicks"] = df_["conversation_type"].apply(lambda x: True if x == 6 else False)
    return df_

def renderlog(start_ts, end_ts):
    ls = read_cosmosDB(start_ts, end_ts)
    df = data_process(ls)
    return df


if __name__ == "__main__":
    start_ts= 1727107200 # 2024/9/24
    end_ts = 1727193600 # 2024/9/25
    df = renderlog(start_ts, end_ts)
    print(df.head())