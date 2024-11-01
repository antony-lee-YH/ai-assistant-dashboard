import re
import spacy
import numpy as np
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



def word_cloud_prcoess(df):
    try:
        nlp = spacy.load("en_core_web_sm") # for 詞性還原
        nlp_eng = English() # for 停用詞處理
    
        df['question_split'] = df['user_question_english'].apply(clean_mark)
        lemma_results = []
        for row in df['question_split']:
            lemmatized_text = perform_lemmatization(nlp, str(row))
            lemmatized_text = remove_stopwords(lemmatized_text)
            lemma_results.append(lemmatized_text)
        df['user_question_english_list'] = np.array(lemma_results, dtype=object).tolist()
        df['user_question_english_list'] = df['user_question_english_list'].apply(lambda x: ",".join(x) if isinstance(x, list) else x)
        
        df = df.drop('question_split', axis=1)
        return df
        
    except Exception as e:
        raise Exception('[woed_cloud.py Error]: %s' %(str(e)+'\n'))

if __name__ == '__main__':
    import pandas as pd
    ls = [{
        'chat_id': 'a46553f6-eabf-469b-94b7-6b0cc6b141c8', 
        'user_question_english': 'hello, does the vc209t have ce certification'
        },
        {
        'chat_id': 'ce03b907-ddf3-4803-af05-ffef575f9696', 
        'user_question_english': 'bluetooth security label'
        }]
    df = pd.DataFrame(ls)
    df = word_cloud_prcoess(df)
    print(df)