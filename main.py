from __future__ import annotations

import logging

from app.config import Config
from app.custom_formatter import init_logging_config
from app.mail_client import MailClient
from app.pdf_handler import decrypt_and_extract

init_logging_config("./log_config.toml")
logger = logging.getLogger(__name__)


def main() -> None:
    cfg = Config.from_env()

    client = MailClient(cfg.imap_server, cfg.imap_port)
    logger.info(f"Connecting to {cfg.email} ...")
    client.connect(cfg.email, cfg.auth_code)

    try:
        logger.info(f"Searching for subject: {cfg.search_subject} ...")
        mail_ids = client.search_mails(cfg.search_subject)

        if not mail_ids:
            logger.info("No matching mails found.")
            return

        logger.info(f"Found {len(mail_ids)} mail(s). Fetching PDF attachments ...")
        if not cfg.download_all:
            mail_ids = mail_ids[:1]

        attachments = client.fetch_pdf_attachments(mail_ids)

        if not attachments:
            logger.info("No PDF attachments found.")
            return

        logger.info(f"Downloaded {len(attachments)} PDF(s).")
        for filename, filepath in attachments:
            logger.info(f"\n--- {filename} ---")
            content = decrypt_and_extract(filepath, cfg.pdf_password)
            logger.info(content)
    except Exception:
        logger.error("Failed to process mails", exc_info=True)
        raise
    finally:
        client.close()


if __name__ == "__main__":
    main()
