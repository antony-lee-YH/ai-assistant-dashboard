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
    query = '''SELECT c.chatId FROM chatLog c WHERE c.chatRenderRequest.chatTime >= %s AND c.chatRenderRequest.chatTime < %s AND c.chatRender.result.returnChatType2 IN ('promotional-activity-consultation', 'specification-consultation', 'product-comparison', 'pre-order-product-service', 'check-product-inventory-status', 'inquire-product-prices', 'user-experience-consultation') AND ARRAY_CONTAINS(c.externalApiLogs, { 'apiName': 'VectorSearch / productNameSearch' }, true) AND c.chatRender.status = 200 AND ARRAY_CONTAINS(c.chatRender.result.render, { 'type': 'selectProduct' }, true) ''' %(start_ts, end_ts)
    results = container.query_items(query, enable_cross_partition_query=True)
    items2 = [item for item in results]
    
    # if df.empty:
    #     raise Exception(f'chatfaq start_ts = {start_ts} and end_ts = {end_ts} data is empty')
    return items, items2



def data_process_response_time(ls1):
    # 回應時間
    chatlog = []
    for chat in ls1:
        start_time = chat.get("chatRenderRequest", {}).get("chatTime", None)
        end_time = (chat.get("chatRender", {}).get("result", {})or {}).get("renderTime", None)
        if start_time is None or end_time is None or end_time - start_time <= 0:
            _time = None
        else:
            _time = end_time - start_time
        chatlog.append({
            "chat_id": chat.get("chatId", None),
            "user_input": chat.get("chatRenderRequest", {}).get("userInput", None),
            "first_response_time": _time,
        })

    # 計算回應時間 (如果有小幫手 資料會有兩筆 會膨脹 所以全部分開處理)
    chatlog_df = pd.DataFrame(chatlog)
    df_time = chatlog_df.copy()[['chat_id', 'first_response_time']].groupby('chat_id').agg({'first_response_time': 'mean'}).reset_index()


    return df_time

def data_process_live_support(ls1):
    # 有沒有出現轉真人的icon
    chatLog_chatRender_result_render_type = []
    for chat in ls1:
        chat_id = chat.get("chatId", None)
        chatLog_chatRender_result_render = (chat.get("chatRender", {}).get("result", {})or {}).get("render", [])
        for ls2 in chatLog_chatRender_result_render:
            chatLog_chatRender_result_render_type.append({
                "chat_id": chat_id,
                "chatRender_result_render_type": ls2.get("type", None),
            })
    
    type_df = pd.DataFrame(chatLog_chatRender_result_render_type)
    show_live_support_window_df = type_df[type_df["chatRender_result_render_type"] == "liveSupport"].copy().drop_duplicates().reset_index(drop=True)
    return show_live_support_window_df

def data_process_select_product(ls2):
    # 出現轉產品小幫手視窗
    type_df = pd.DataFrame(ls2)
    type_df = type_df.drop_duplicates().reset_index(drop=True)
    type_df['show_select_product_window'] = True
    return type_df

def chatlog(start_ts, end_ts):
    ls1, ls2 = read_cosmosDB(start_ts, end_ts)
    df_time = data_process_response_time(ls1)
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
    start_ts= 1727366400 
    end_ts = 1727366400+86400
    df = chatlog(start_ts, end_ts)
    print(df.head())
