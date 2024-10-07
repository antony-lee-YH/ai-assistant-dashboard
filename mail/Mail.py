import smtplib
from email.mime.image import MIMEImage
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.header import Header
import codecs

from time import localtime, strftime
timestamp = lambda : strftime("%Y-%m-%d %H:%M:%S", localtime())

def br(msg):  #workaround for auto line break because of css not working.
	len_limit=40
	s = [msg[i*len_limit:i*len_limit+len_limit] for i in range(int(len(msg)/len_limit+1))]
	return '\n'.join(s)

def SendMail(receiver, msg, Subject = 'Scheduled Task Notice', importance = False):
	
	host = 'relay-b.asus.com'
	port = 25
	mail_user = 'Server_Notice'
	mail_pwd = 'qQtWj3M3'
	mail_addr = mail_user + '@asus.com'
	smtpserver = smtplib.SMTP(host, port)
	rec = ';'.join(receiver)
	#header = 'To:' + rec + '\n' + 'From: ' + mail_addr  + '\n' + 'Subject:testing \n\n'
	#print(header)
	
	msgRoot = MIMEMultipart('related')
	msgRoot['From'] = Header(mail_addr , 'utf-8')
	msgRoot['To'] =  Header(rec, 'utf-8')
	msgRoot['Subject'] = Header(Subject, 'utf-8')
    
	if importance:
		msgRoot['Importance'] = 'High'
	 
	msgAlternative = MIMEMultipart('alternative')
	msgRoot.attach(msgAlternative)
	
	#Mail Content
	f = codecs.open("D:/Scheduled_Task/AI Assistant Dashboard/mail/Mail_template.html", 'r', 'utf-8')
	html = str(f.read())
	html = html.replace("[TITLE]", 'Scheduled Task Notice')
	html = html.replace("[TASK]", msg.get('TASK', ''))
	html = html.replace("[SERVER]", msg.get('SERVER', ''))
	html = html.replace("[TIME]", timestamp())
	html = html.replace("[MESSAGE]", msg.get('MESSAGE', ''))
	mail_msg = html

	msgAlternative.attach(MIMEText(mail_msg, 'html', 'utf-8'))
	# 指定图片为当前目录
	fp = open('D:/Scheduled_Task/Genio Service/mail/Asusbanner.png', 'rb')
	msgImage = MIMEImage(fp.read())
	fp.close()
	 
	# 定义图片 ID，在 HTML 文本中引用
	msgImage.add_header('Content-ID', '<image1>')
	msgRoot.attach(msgImage)
	
	
	
	smtpserver.sendmail(mail_addr, receiver, msgRoot.as_string())
	print('done!')
	smtpserver.close()
	
	





