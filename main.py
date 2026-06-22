from __future__ import annotations

import logging
from pathlib import Path

from dotenv import load_dotenv
from rich.console import Console
from rich.table import Table

from app.config import Config
from app.mail_client import MailClient
from app.pdf_handler import decrypt_and_extract
from app.statement_parser import parse_scb_statement, summarize_statements

load_dotenv(Path(__file__).parent / ".env")

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s - %(message)s"
)
logger = logging.getLogger(__name__)

console = Console()


def render_summary(summary) -> None:
    from rich.text import Text

    table = Table(box=None)
    table.add_column("Period", style="cyan", no_wrap=True)
    table.add_column("Date", style="cyan", no_wrap=True)
    table.add_column("Description")
    table.add_column("Amount", justify="right")

    rows = []
    for stmt in summary.statements:
        for txn in stmt.transactions:
            rows.append((txn.date, stmt.period, txn.description, txn.amount))
    rows.sort(key=lambda r: r[0])

    for date, period, desc, amount in rows:
        is_repayment = "信用卡还款" in desc
        style_color = "green" if is_repayment else "red"
        amount_text = Text(f"￥{amount:>8.2f}")
        amount_text.stylize(style_color)
        table.add_row(period, date, desc, amount_text)

    console.print("")
    console.print(table)
    console.print("")
    console.print(f"Total spending: {summary.spending_count} txns")


def main() -> None:
    cfg = Config.from_env()

    client = MailClient(cfg.imap_server, cfg.imap_port)
    logger.info(f"Connecting to {cfg.email} ...")
    client.connect(cfg.email, cfg.auth_code)

    try:
        logger.info(f"Searching for subject: {cfg.search_subject} ...")
        mail_ids = client.search_across_folders(
            cfg.search_subject,
            folders=cfg.search_folders,
            since=cfg.search_since,
            before=cfg.search_before,
        )

        if not mail_ids:
            logger.info("No matching mails found.")
            return

        logger.info(f"Found {len(mail_ids)} mail(s).")
        client.list_mails(mail_ids, limit=100)

        logger.info("Fetching PDF attachments ...")
        attachments = client.fetch_pdf_attachments(mail_ids)

        if not attachments:
            logger.info("No PDF attachments found.")
            return

        logger.info(f"Downloaded {len(attachments)} PDF(s). Parsing statements ...")

        statements = []
        for filename, filepath in attachments:
            content = decrypt_and_extract(filepath, cfg.pdf_password)
            stmt = parse_scb_statement(content)
            if stmt:
                statements.append(stmt)

        if statements:
            summary = summarize_statements(statements)
            render_summary(summary)
        else:
            logger.info("No statements could be parsed from PDFs.")
    except Exception:
        logger.error("Failed to process mails", exc_info=True)
        raise
    finally:
        client.close()


if __name__ == "__main__":
    main()
