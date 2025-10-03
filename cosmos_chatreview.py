import sys
import pandas as pd
from azure.cosmos import CosmosClient

def read_cosmosDB(start_ts, end_ts):
    url = "https://aocc-cosmosdb.documents.azure.com:443"
    key = "w8La4vFtkLYrDhCRoLsnsN64fPEnlQSqwby9UPj8fgPQnDadnym7T8YDGhDNJai4wKaOmh5cR2d1ACDb5ASlwA=="

    client = CosmosClient(url, credential=key, consistency_level='Session')

    database_name = "aocc-ai-assistant"
    container_name = "chatReview"

    database = client.get_database_client(database_name)
    container = database.get_container_client(container_name)

    # 開始讀的內容
    query = f"SELECT * FROM c WHERE c._ts >= {start_ts} and c._ts < {end_ts}"
    results = container.query_items(query, enable_cross_partition_query=True)
    items = [item for item in results]
    
    # if df.empty:
    #     raise Exception(f'chatfaq start_ts = {start_ts} and end_ts = {end_ts} data is empty')
    return items



def data_process(items):
    chat_review = []
    for chat in items:
        sessionId = chat.get("sessionId", None)
        rating = chat.get("rating", None)
        message = chat.get("message", None)
        feedback_message_session = sessionId if rating!=None else None
        feedback_message = message if rating!=None else None
        id_ = chat.get("id", None)
        chat_list = chat.get("chats", [])
        if len(chat_list) == 0:
            chat_review.append({
                "chat_id": None,
                "feedback_chat_rating": None,
                "feedback_chat_message": None,
                "feedback_chat_type_list": None,
                "feedback_rating": rating,
                "feedback_message_session": feedback_message_session,
                "feedback_message": feedback_message,
                "chat_review_id": id_
            })
        else:
            for chat2 in chat_list:
                chat_review.append({
                    "chat_id": chat2.get("chatId", None),
                    "feedback_chat_rating": chat2.get("rating", None),
                    "feedback_chat_message": chat2.get("message", None),
                    "feedback_chat_type_list": chat2.get("complainTypeList", []),
                    "feedback_rating": rating,
                    "feedback_message_session": feedback_message_session,
                    "feedback_message": feedback_message,
                    "chat_review_id": id_
                })

    df = pd.DataFrame(chat_review)
    df['feedback_chat_rating'] = df['feedback_chat_rating'].astype(float)
    return df

def chatreview(start_ts, end_ts):
    ls = read_cosmosDB(start_ts, end_ts)
    # print(len(ls))
    df = data_process(ls)
    # print(df.shape)
    return df


if __name__ == '__main__':
    start_ts= 1758459984 # 2025/9/24
    end_ts = 1759420800 # 2025/9/25
    df = chatreview(start_ts, end_ts)
    # 95fc0405-63eb-43d4-a3c7-3fd073691cf1
    print(df.head())