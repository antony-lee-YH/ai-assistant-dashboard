"""
Email
https://stackoverflow.com/questions/3362600/how-to-send-email-attachments
"""

# from asyncio.constants import LOG_THRESHOLD_FOR_CONNLOST_WRITES
import smtplib
# from os.path import basename
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
# from email.utils import COMMASPACE, formatdate


def send_mail(send_from, send_to, subject, text, log_fullpath, log_filename):
    #--------------- 變數宣告 ---------------
    msg = MIMEMultipart()
    msg['From'] = send_from
    msg['To'] = send_to
    # msg['Date'] = formatdate(localtime=True)
    msg['Subject'] = subject
    msg.attach(MIMEText(text))
    # msg.attach(MIMEText('MBCCL Import Excel Error.','plain','utf-8'))
    #------------------------------

    with open(log_fullpath, 'rb') as file:
            # filecontent=file.read()
        attach = MIMEApplication(file.read())
        attach.add_header('Content-Disposition',f'attachment;filename={log_filename}')
    msg.attach(attach)        

    smtpObj = smtplib.SMTP('relay-b.asus.com')
    smtpObj.sendmail(send_from, send_to, msg.as_string())
    smtpObj.close()

"""
    try:
        # --------------- Email Message---------------
        msg['Subject'] = 'MBCCL Import Excel Error.'
        msg.attach(MIMEText('MBCCL Import Excel Error.','plain','utf-8'))
        with open(log_fullpath, 'rb') as file:
            # filecontent=file.read()
            attach = MIMEApplication(file.read())
        # attach.add_header('Content-Disposition','attachment',filename=str(log_filename))
        attach.add_header('Content-Disposition',f'attachment;filename={log_filename}')
        msg.attach(attach)
        # mime=MIMEText(filecontent, 'base64', 'utf-8')   
        # mime['Content-Type']='application/octet-stream'   
        # mime['Content-Disposition']='attachment; filename='test.txt''            
        # msg.attach(MIMEText(open(log_filename).read()))
        smtpObj = smtplib.SMTP('relay-b.asus.com')
        smtpObj.sendmail(sender, receivers, msg.as_string())
        smtpObj.close()
    except smtplib.SMTPException:
        logger.info("Error: unable to send email")
"""


# send_mail('MBCCL <TP-SQLSSIS-V02@asus.com>', 'Camel_Lo@asus.com', 'MBCCL Import Excel Error.', 'MBCCL Import Excel Error.', 'D:\Python_Project\FileUpload\_Log\MBCCL_20220920_154352.log', 'MBCCL_20220920_154352.log')
