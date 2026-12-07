"""Send the registration code through the configured TLS-only SMTP relay."""
from email.headerregistry import Address
from email.message import EmailMessage
import os
import smtplib
import ssl


def settings():
    host = os.getenv('AUTH_SMTP_HOST', 'smtp.qq.com').strip()
    sender = os.getenv('AUTH_SMTP_USER', '').strip()
    password = os.getenv('AUTH_SMTP_PASSWORD', '').strip()
    if not host or not sender or not password:
        raise ValueError('Missing registration mail configuration')
    port = int(os.getenv('AUTH_SMTP_PORT', '465'))
    if not 1 <= port <= 65535:
        raise ValueError('Invalid SMTP port')
    return host, port, sender, password


def send_code(config, recipient, code, ttl_seconds, *, action='注册'):
    host, port, sender, password = config
    message = EmailMessage()
    message['Subject'] = f'海峡志愿{action}验证码'
    message['From'] = Address(display_name='海峡志愿', addr_spec=sender)
    message['To'] = Address(addr_spec=recipient)
    message.set_content(
        f'你的海峡志愿{action}验证码为 {code}。\n\n'
        f'验证码在 {ttl_seconds // 60} 分钟内有效。如果你没有申请{action}，可以忽略此邮件。'
    )
    context = ssl.create_default_context()
    with smtplib.SMTP_SSL(host, port, timeout=8, context=context) as smtp:
        smtp.login(sender, password)
        smtp.send_message(message, from_addr=sender, to_addrs=[recipient])
