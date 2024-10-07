import pytz
from datetime import datetime

def convert_to_utc_plus_8(timestamp):
    timestamp = datetime.utcfromtimestamp(timestamp)
    timestamp = timestamp.replace(tzinfo=pytz.UTC).astimezone(pytz.timezone('Asia/Taipei'))
    return timestamp.replace(tzinfo=None)