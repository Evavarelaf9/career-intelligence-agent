"""Envio opcional do resumo por SMTP. Sem configuração, não faz nada."""

from __future__ import annotations

import smtplib
from email.message import EmailMessage

from app.config import Settings


def send_report(cfg: Settings, subject: str, text: str, html_body: str) -> bool:
    if not (cfg.smtp_host and cfg.email_from and cfg.email_to):
        return False
    msg = EmailMessage()
    msg["Subject"] = subject
    msg["From"] = cfg.email_from
    msg["To"] = cfg.email_to
    msg.set_content(text)
    msg.add_alternative(html_body, subtype="html")
    with smtplib.SMTP(cfg.smtp_host, cfg.smtp_port, timeout=30) as server:
        server.starttls()
        if cfg.smtp_user and cfg.smtp_password:
            server.login(cfg.smtp_user, cfg.smtp_password)
        server.send_message(msg)
    return True
