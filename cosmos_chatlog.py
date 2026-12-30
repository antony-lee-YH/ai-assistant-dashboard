import sys
import pandas as pd
from azure.cosmos import CosmosClient

def read_cosmosDB(start_ts, end_ts):
    url = "https://aocc-cosmosdb.documents.azure.com:443"
    key = "w8La4vFtkLYrDhCRoLsnsN64fPEnlQSqwby9UPj8fgPQnDadnym7T8YDGhDNJai4wKaOmh5cR2d1ACDb5ASlwA=="

    client = CosmosClient(url, credential=key, consistency_level='Session')

    database_name = "aocc-ai-assistant"
    container_name = "chatLog"

    database = client.get_database_client(database_name)
    container = database.get_container_client(container_name)

    # 開始讀的內容
    query = f"SELECT * FROM c WHERE c.chatRenderRequest.chatTime >= {start_ts} AND c.chatRenderRequest.chatTime < {end_ts}"
    results = container.query_items(query, enable_cross_partition_query=True)
    items = [item for item in results]


    # 這是dicky給的code 判斷產品小幫手有沒有出現
    query = '''SELECT c.chatId FROM chatLog c WHERE c.chatRenderRequest.chatTime >= %s AND c.chatRenderRequest.chatTime < %s AND c.chatRender.result.returnChatType2 IN ('promotional-activity-consultation', 'specification-consultation', 'product-comparison', 'pre-order-product-service', 'check-product-inventory-status', 'inquire-product-prices', 'user-experience-consultation') AND (ARRAY_CONTAINS(c.externalApiLogs, { 'apiName': 'VectorSearch / productNameSearch' }, true) OR ARRAY_CONTAINS(c.externalApiLogs, { 'apiName': 'WisdomCore / RetrieveProduct' }, true)) AND c.chatRender.status = 200 AND ARRAY_CONTAINS(c.chatRender.result.render, { 'type': 'selectProduct' }, true)''' %(start_ts, end_ts)
    results = container.query_items(query, enable_cross_partition_query=True)
    items2 = [item for item in results]

    # renderTime 來源新增 cognitiveSearchAiaAgentLog (Agent Center)：
    # 欄位路徑跟 chatLog 一樣是 chatRender.result.renderTime / requestTime，
    # 但 chat_id 跟 chatLog 不重疊 (同一 session 的不同輪次會分別落在兩邊)，所以用 union 而非 join 合併
    cog_container = database.get_container_client("cognitiveSearchAiaAgentLog")
    cog_query = f"SELECT * FROM c WHERE c.requestTime >= {start_ts} AND c.requestTime < {end_ts}"
    cog_results = cog_container.query_items(cog_query, enable_cross_partition_query=True)
    items3 = [item for item in cog_results]

    # if df.empty:
    #     raise Exception(f'chatfaq start_ts = {start_ts} and end_ts = {end_ts} data is empty')
    return items, items2, items3



def _response_time_from_items(ls):
    """Preserve response-time columns even when no documents are returned."""
    # 回應時間   chatRender.result.renderTime - requestTime (jira DV2IN1-27135)
    # null 情況
    # (1). 相減<=0
    # (2). log找不到欄位
    # (3). 同一個chat id 有多筆(ex小幫手) teams和pm確認過 給null
    chatlog = []
    #  處理多筆問題  => 同一個chat id 有多筆
    seen_chat_ids = set()
    repeated_chat_ids = set()
    for chat in ls:
        chat_id = chat.get("chatId", None)
        if chat_id in seen_chat_ids:
            repeated_chat_ids.add(chat_id)
        else:
            seen_chat_ids.add(chat_id)

    seen_chat_ids.clear() # 清空 seen_chat_ids

    for chat in ls:
        chat_id = chat.get("chatId", None)
        if chat_id in repeated_chat_ids or chat_id in seen_chat_ids:
            if chat_id not in seen_chat_ids:
                chatlog.append({
                    "chat_id": chat_id,
                    "first_response_time": None,
                })
            seen_chat_ids.add(chat_id)
            continue

        try:
            start_time = chat.get("requestTime", None)
        except:
            start_time = None

        try:
            end_time = (chat.get("chatRender", {}).get("result", {}) or {}).get("renderTime", None)
        except:
            end_time

        # 相減<=0 or log找不到欄位
        if start_time is None or end_time is None or end_time - start_time <= 0:
            # print(f"chat_id: {chat_id} start_time: {start_time} end_time: {end_time}")
            _time = None
        else:
            _time = end_time - start_time

        chatlog.append({
            "chat_id": chat_id,
            "first_response_time": _time,
        })
        seen_chat_ids.add(chat_id)

    df_time = pd.DataFrame(chatlog, columns=["chat_id", "first_response_time"])
    return df_time


def data_process_response_time(ls1, ls_cog=None):
    # renderTime 現在分兩個 container: chatLog + cognitiveSearchAiaAgentLog (Agent Center)
    # 兩邊 chat_id 不重疊 (同一 session 的不同輪次會分別落在兩邊)，所以是 union 不是 join
    df_time = _response_time_from_items(ls1)
    if ls_cog:
        df_time_cog = _response_time_from_items(ls_cog)
        df_time = pd.concat([df_time, df_time_cog], ignore_index=True).drop_duplicates(subset="chat_id", keep="first")
    return df_time

def data_process_live_support(ls1):
    """Return live-support rows with merge columns, including for empty renders."""
    # 有沒有出現轉真人的icon
    chatLog_chatRender_result_render_type = []
    for chat in ls1:
        chat_id = chat.get("chatId", None)
        try:
            chatLog_chatRender_result_render = (chat.get("chatRender", {}).get("result", {})or {}).get("render", []) or []
        except:
            continue
        for ls2 in chatLog_chatRender_result_render:
            chatLog_chatRender_result_render_type.append({
                "chat_id": chat_id,
                "chatRender_result_render_type": ls2.get("type", None),
            })
    
    type_df = pd.DataFrame(
        chatLog_chatRender_result_render_type,
        columns=["chat_id", "chatRender_result_render_type"],
    )
    show_live_support_window_df = type_df[type_df["chatRender_result_render_type"] == "liveSupport"].copy().drop_duplicates().reset_index(drop=True)
    return show_live_support_window_df

def data_process_select_product(ls2):
    # 出現轉產品小幫手視窗
    type_df = pd.DataFrame(ls2)
    type_df = type_df.drop_duplicates().reset_index(drop=True)
    if not type_df.empty:
        type_df['show_select_product_window'] = True
    else:
        type_df = pd.DataFrame(columns=['chatId', 'show_select_product_window'])
    return type_df

def chatlog(start_ts, end_ts):
    ls1, ls2, ls3 = read_cosmosDB(start_ts, end_ts)
    df_time = data_process_response_time(ls1, ls3)
    df_live_support = data_process_live_support(ls1)
    df_select_product = data_process_select_product(ls2)
    
    df = df_time.merge(df_live_support, on="chat_id", how="left")
    df['show_live_support_window'] = df['chatRender_result_render_type'].apply(lambda x: True if x == "liveSupport" else False)
    df = df.drop(columns = ['chatRender_result_render_type'])
    df = df.merge(df_select_product, left_on="chat_id", right_on = 'chatId', how="left")
    df['show_select_product_window'] = df['show_select_product_window'].apply(lambda x: x if x == True else False)
    df = df.drop(columns = ['chatId'])

    return df


if __name__ == '__main__':
    start_ts= 1739332800-86400*3 #2025/02/12 12:00:00
    end_ts = 1739332800+86400
    df = chatlog(start_ts, end_ts)
    print(df.head())
