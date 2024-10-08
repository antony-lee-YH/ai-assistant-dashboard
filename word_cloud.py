import re
import spacy
from spacy.lang.en import English


## 刪除標點符號
def clean_mark(text):
    clean_text = re.sub('[^a-zA-Z0-9+\s|,|.]','',str(text))
    return clean_text


## 詞性還原 + 留下 名詞 動詞 形容詞
def perform_lemmatization(nlp, text):
    lemmatized_tokens = []
    included_pos = ["NOUN", "VERB", "ADJ", "PROPN"]
    doc = nlp(text)
    for token in doc:
        if token.pos_ in included_pos:
            lemmatized_tokens.append(token.lemma_)
    return lemmatized_tokens


## 停用詞處理 => 刪除一些常見的沒有用的詞
def remove_stopwords(tokens):
    mystop = [',', '.', '...', ' ', 'nt', 's', 'g', 'want', 'f', 'do']
    return [word.lower() for word in tokens if word.lower() not in mystop]



def prcoess_data(df):
    nlp = spacy.load("en_core_web_sm") # for 詞性還原
    nlp_eng = English() # for 停用詞處理

    df['question_split'] = df['question_'].apply(clean_mark)
    ## 資料處理
    try:
        nlp = spacy.load("en_core_web_sm") # for 詞性還原
        nlp_eng = English() # for 停用詞處理
    
        # ### strat
        df['question'] = df['question_'].apply(clean_mark)
        
        lemma_results = []
    
        for row in df['question_1']:
            lemmatized_text = perform_lemmatization(nlp, str(row))
            lemmatized_text = remove_stopwords(lemmatized_text)
            lemma_results.append(lemmatized_text)
        df['question_2'] = np.array(lemma_results).tolist()
        
        df = df.explode('question_2')
    
        df = df[['chat_id', 'question_', 'question_1', 'question_2', 'chat_create_date']]
        df['sync_cdt'] = pd.to_datetime(datetime.now())
        
        fwrite(logfile, '-----------(word cloud)Susses! %s Prcoess Data: %s --------------- \n' %(timestamp(), df.shape[0]))
        
        return df
        
    except Exception as e:
        fwrite(logfile, '[%s] Date Processing Error(word cloud prcoess_data): %s' %(timestamp(), str(e)+'\n'))
        mail_content['MESSAGE'] = '[Date Processing Error(word cloud prcoess_data)]:' + str(e)
        Mail.SendMail(mail_list, mail_content)
        sys.exit()
