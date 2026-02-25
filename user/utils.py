from smtplib import SMTPSenderRefused

from django.core.mail import send_mail as django_send_mail
from django.conf import settings
from django.utils import timezone

from core.base.logger import logger


def email_verify(email, code):
    from user.models import EmailVerification
    logger.debug(f"email_verify: {email}, {code}")
    try:
        is_email_virified = EmailVerification.objects.get(email=email, code=code)
    except:
        return False, "인증 코드가 일치하지 않습니다."

    if is_email_virified.expired_time < timezone.now():
        return False, "이메일 인증 유효기간이 지났습니다."

    return True, ""


def send_mail(to, title, content):
    if isinstance(to, str):
        to = [to]
    try:
        django_send_mail(
            title,
            content,
            settings.EMAIL_HOST_USER,
            to,
            fail_silently=False,
        )
    except SMTPSenderRefused as e:
        logger.error(f"{to} email이 유효하지 않습니다.")
        logger.error(e)
