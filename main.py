from cosmos_chatfaq import chatfaq
from cosmos_chatlog import chatlog
from cosmos_chatreview import chatreview
from cosmos_renderlog import renderlog
from word_cloud import word_cloud_prcoess
from update_gcp import update_gcp
import pandas as pd
import numpy as np
from datetime import datetime, timezone, timedelta

import sys 
import traceback # for error handling

from time import strftime, localtime
timestamp = lambda : strftime("%Y-%m-%d %H:%M:%S", localtime())

# mail
# mail_path = 'D:/Scheduled_Task/AI Assistant Dashboard/mail/' # mail
mail_path = 'D:/AI Assistant Dashboard/mail/' # mail
import importlib.util
spec = importlib.util.spec_from_file_location("sendMail", mail_path+"Mail.py")
Mail = importlib.util.module_from_spec(spec)
spec.loader.exec_module(Mail)
mail_content = {'TASK':'AIA Dashboard', 'SERVER':'172.22.37.31'}
with open(mail_path+'mail_list.txt', 'r') as f:
	ml = f.readlines()
mail_list = [m.strip() for m in ml if not m.startswith('#')]

# log
# logfile = 'D:/Scheduled_Task/AI Assistant Dashboard/aia_log.txt'
logfile = 'D:/AI Assistant Dashboard/aia_log.txt'
def fwrite(filename, msg):
    print(msg)
    with open(filename, 'a', encoding='utf-8') as fp:
        fp.write(msg)



def get_ts():
    # Create a timezone for UTC+8
    utc_plus_8 = timezone(timedelta(hours=8))
    # Get the current date and set the time to 0:00 (midnight) with the UTC+8 timezone
    midnight_today_utc8 = datetime.now(utc_plus_8).replace(hour=0, minute=0, second=0, microsecond=0)
    # Convert to a 10-digit timestamp
    timestamp_10_digits_utc8 = int(midnight_today_utc8.timestamp())
    return timestamp_10_digits_utc8

# df['chat_id'].duplicated().any()
# df[['session_id', 'chat_order']].duplicated().any()
def data_preprocessing(end_ts = get_ts(), n_days = 1):
    # Load data
    start_ts = end_ts - n_days * 86400
    fwrite(logfile, '>>>>>>>> [%s] %s' %(timestamp(), '(1/5)start read cosmos(renderlog) \n'))
    cosmos_renderlog, mini_ts = renderlog(start_ts, end_ts)
    mini_ts = mini_ts-86400
    fwrite(logfile, '>>>>>>>> [%s] %s' %(timestamp(), f'(2/5)start read cosmos(others) and mini_ts = {mini_ts} \n'))
    cosmos_chatfaq = chatfaq(mini_ts, end_ts)
    fwrite(logfile, '>>>>>>>>>>>> [%s] %s' %(timestamp(), f'(2/5 - 1/3) chatfaq done! \n'))
    cosmos_chatlog = chatlog(mini_ts, end_ts)
    fwrite(logfile, '>>>>>>>>>>>> [%s] %s' %(timestamp(), f'(2/5 - 2/3) chatlog done! \n'))
    cosmos_chatreview = chatreview(mini_ts, end_ts)
    fwrite(logfile, '>>>>>>>>>>>> [%s] %s' %(timestamp(), f'(2/5 - 3/3) chatreview done! \n'))
    
    # 以 renderlog 為主表 開始往後確認資料
    # chat_id 可以直接對的資料
    fwrite(logfile, '>>>>>>>> [%s] %s' %(timestamp(), '(3/5)start data merge \n'))
    df = pd.merge(cosmos_renderlog, cosmos_chatfaq, on='chat_id', how='left')
    df = pd.merge(df, cosmos_chatlog, on='chat_id', how='left')

    fwrite(logfile, '>>>>>>>> [%s] %s' %(timestamp(), '(4/5)start data process \n'))
    # chat_id 不能直接對的資料(如果針對整個session的評論 只有session_id)  chatreview
    ### step1 針對chat評論的 直接串接
    cosmos_chatreview_chatid_notna = cosmos_chatreview.copy()[cosmos_chatreview['chat_id'].notna()]
    df = pd.merge(df, cosmos_chatreview_chatid_notna, on='chat_id', how='left')
    ### step2 針對session評論的 用session_id串接
    cosmos_chatreview_chatid_isna = cosmos_chatreview.copy()[cosmos_chatreview['feedback_message_session'].notna()]
    cosmos_chatreview_chatid_isna = cosmos_chatreview_chatid_isna[['feedback_message_session', 'feedback_rating', 'chat_review_id', 'feedback_message']]
    cosmos_chatreview_chatid_isna = cosmos_chatreview_chatid_isna.rename(columns={'feedback_message_session':'session_id_', 
                                                                                  'feedback_rating':'rating', 
                                                                                  'chat_review_id':'id_', 
                                                                                  'feedback_message':'feedback_message_2'}).drop_duplicates(subset=['session_id_'])
    df = pd.merge(df, cosmos_chatreview_chatid_isna, left_on='session_id', right_on = 'session_id_', how='left')
    ### step3 合併兩個結果
    df['feedback_message_session'] = np.where(df['session_id_'].notna(), df['session_id_'], df['feedback_message_session'])
    df['feedback_rating'] = np.where(df['rating'].notna(), df['rating'], df['feedback_rating'])
    df['chat_review_id'] = np.where(df['id_'].notna(), df['id_'], df['chat_review_id'])
    df['feedback_message'] = np.where(df['feedback_message_2'].notna(), df['feedback_message_2'], df['feedback_message'])
    df = df.drop(columns = ['session_id_', 'rating', 'id_'])#

    # hint_clicks_intent   
    # renderLog.history.conversationType = 2(hint_clicks_intent_pre = true) 
    # 條件下 前一句的 chatfaq.extract.intent_type2(intent_type2)
    # 如果 hint_clicks_intent = only-chat -> chit-chat 20250306
    df_ = df.copy()[['session_id', 'chat_order', 'intent_type2']].rename(columns={'intent_type2': 'intent_type2_pre'})
    df_['chat_order'] = df_['chat_order'] + 1
    df = pd.merge(df, df_, on=['session_id', 'chat_order'], how='left')  
    df['hint_clicks_intent_'] = df.apply(lambda row: row['intent_type2_pre'] if row['hint_clicks_intent_pre'] == True else None, axis=1) 
    df['hint_clicks_intent'] = np.where(df['hint_clicks_intent_'] == 'only-chat', 'chit-chat', df['hint_clicks_intent_'])
    #
    df = df.drop(columns = ['intent_type2_pre', 'hint_clicks_intent_pre', 'hint_clicks_intent_'])


    fwrite(logfile, '>>>>>>>> [%s] %s' %(timestamp(), '(5/5)start word cloud \n'))
    # 文字雲
    df = word_cloud_prcoess(df)

    # 清除查資料用的id
    df = df.drop(columns = ['renderlog_id', 'chat_review_id'])

    # 所有欄位
    df = df[[
        "session_date","session_id","chat_id","site","chat_order","system_code","chat_time","conversation_type",
        "cus_id","user_input","chat_create_date_ts","chat_create_date","kb_list","product_line_mkt","product_line_csc",
        "complaint_level","intent_type1","intent_type2","intent_source","intent_similarity","faq_similarity",
        "request_series","policy_violation","user_question_english","user_question_english_list","merge_user_input",
        "greeting_hint_clicks","hint_clicks_intent","more_rec_clicks","chat_like_flag","switchboard_replay_date",
        "switchboard_replay_date_ts","feedback_chat_rating","feedback_message","feedback_chat_message","feedback_chat_type_list",
        "feedback_rating","feedback_message_session","show_live_support_window","show_select_product_window",
        "submit_select_product","first_response_time",]]
    df['show_live_support_window'] = df['show_live_support_window'].astype(bool)
    df['show_select_product_window'] = df['show_select_product_window'].astype(bool)
    df['feedback_rating'] = df['feedback_rating'].astype(float)
    
    # list to string
    df['kb_list'] = df['kb_list'].apply(lambda x: ','.join(map(str, x)) if isinstance(x, list) else ('' if pd.isnull(x) else x))
    df['product_line_mkt'] = df['product_line_mkt'].apply(lambda x: ','.join(map(str, x)) if isinstance(x, list) else ('' if pd.isnull(x) else x))
    df['request_series'] = df['request_series'].apply(lambda x: ','.join(map(str, x)) if isinstance(x, list) else ('' if pd.isnull(x) else x))
    df['feedback_chat_type_list'] = df['feedback_chat_type_list'].apply(lambda x: ','.join(map(str, x)) if isinstance(x, list) else ('' if pd.isnull(x) else x))

    return df



def main():
    fwrite(logfile, '-------')
    n_days_ = 3 # 改時間改這裡，預設讀前3天
    txt_ = f'Start data preprocessing... n_days = {n_days_}'
    # txt_ = f'Start data preprocessing... check data timestamp = 1731565590'
    fwrite(logfile, '>>>> [%s] %s' %(timestamp(), txt_+'\n'))

    try:
        df = data_preprocessing(
            end_ts = get_ts(),
            # end_ts = 1731565610,
            n_days = n_days_
        )
        txt_ = f'Data preprocessing done. len(df) = {len(df)}'
        fwrite(logfile, '>>>> [%s] %s' %(timestamp(), txt_+'\n'))

        update_gcp(df)
        txt_ = f'GCP updated done. len(df) = {len(df)}'
        fwrite(logfile, '>>>> [%s] %s' %(timestamp(), txt_+'\n'))
        
        return None
    except Exception as e:
        fwrite(logfile, '[%s] Error: %s' %(timestamp(), str(e)+'\n'))
        tb = traceback.format_exc()
        fwrite(logfile, tb+'\n')
        mail_content['MESSAGE'] = '[ERROR]:' + str(e)
        Mail.SendMail(mail_list, mail_content)
        sys.exit()


if __name__ == '__main__':
    main()   # 新版本 更新: aia_cosmos_data

    # # write process log
    # logfile1 = 'D:/Scheduled_Task/Email Copilot/api_monitor/count_job/daily_log.txt'
    # with open(logfile1, 'a', encoding='utf-8') as fp:
    #     msg = f'{timestamp()} aia dashboard main.py done!\n'
    #     fp.write(msg)
    
    # import pandas as pd
    # df = pd.read_excel(f'D:/Scheduled_Task/Email Copilot/api_monitor/count_job/today.xlsx')
    # df_ls = {
    #     'job_name': 'aia dashboard main.py',
    #     'status': 'done',
    #     'time': timestamp()
    # }
    # df_new = pd.DataFrame(df_ls, index=[0])
    # df = pd.concat([df, df_new], ignore_index=True)
    # df.to_excel('D:/Scheduled_Task/Email Copilot/api_monitor/count_job/today.xlsx', index=False)

