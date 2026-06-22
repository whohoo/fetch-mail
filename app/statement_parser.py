from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Tuple


@dataclass
class Transaction:
    date: str
    description: str
    amount: float


@dataclass
class Statement:
    period: str
    card_last4: str
    transactions: List[Transaction]


@dataclass
class Summary:
    statements: list[Statement]
    total_spending: float
    total_refund: float
    spending_count: int
    refund_count: int
    merchant_totals: dict[str, float]


def parse_scb_statement(text: str) -> Statement | None:
    period = _extract_period(text)
    if not period:
        return None

    card_last4 = _extract_card_last4(text)
    year = int(period[:4])
    end_year = int(period.split("-")[-1][:4])

    raw_transactions = _extract_transactions(text)
    parsed: list[Transaction] = []
    for txn_date_str, desc, amt in raw_transactions:
        raw_month = int(txn_date_str[:2])
        raw_day = txn_date_str[3:]

        # Determine year from statement cycle context
        # If cycle crosses year boundary (e.g. 202512-202601)
        end_month = int(period.split("-")[-1][5:7])
        if end_year > year and raw_month <= end_month:
            txn_year = end_year
        elif end_year < year and raw_month >= 1:
            txn_year = end_year
        else:
            txn_year = year

        parsed.append(
            Transaction(
                date=f"{txn_year}-{raw_month:02d}-{raw_day}",
                description=desc.strip(),
                amount=amt,
            )
        )

    return Statement(period=period, card_last4=card_last4, transactions=parsed)


def _extract_period(text: str) -> str | None:
    match = re.search(
        r"账单周期[\s\S]*?(\d{4}/\d{2}/\d{2})-(\d{4}/\d{2}/\d{2})", text
    )
    if match:
        return f"{match.group(1)}-{match.group(2)}"
    return None


def _extract_card_last4(text: str) -> str:
    match = re.search(r"主\s*卡[：:]\s*[*\s]*(\d{4})", text)
    return match.group(1) if match else ""


def _extract_transactions(text: str) -> list[tuple[str, str, float]]:
    # Find the section between "人民币交易明细" and "***END***"
    start = text.find("人民币交易明细")
    end = text.find("***END***")
    if start == -1 or end == -1 or end <= start:
        return []

    section = text[start:end]

    # Skip header lines up to and including the card number line
    card_match = re.search(r"主\s*卡.*", section)
    if card_match:
        data_start = card_match.end()
    else:
        data_start = section.find("\n", section.find("记账币种/金额"))
        if data_start == -1:
            return []
        data_start = section.find("\n", data_start + 1)
        if data_start == -1:
            return []

    data_text = section[data_start:]

    lines = [l.strip() for l in data_text.split("\n") if l.strip()]

    results: list[tuple[str, str, float]] = []
    i = 0
    while i < len(lines):
        # Each transaction starts with a date line (MM/DD)
        if not re.match(r"^\d{2}/\d{2}$", lines[i]):
            i += 1
            continue

        txn_date = lines[i]
        i += 1

        # Next line should be posting date (MM/DD)
        if i < len(lines) and re.match(r"^\d{2}/\d{2}$", lines[i]):
            i += 1
        else:
            continue

        # Description: collect lines until we hit an amount line
        desc_parts: list[str] = []
        while i < len(lines):
            if re.match(r"^[￥¥]\s*[-]?\d+(?:\.\d+)?", lines[i]):
                break
            if re.match(r"^\d{2}/\d{2}$", lines[i]):
                break
            desc_parts.append(lines[i])
            i += 1

        if not desc_parts:
            continue
        description = "".join(desc_parts)

        # Amount line
        if i < len(lines) and re.match(r"^[￥¥]", lines[i]):
            amt_str = lines[i].replace("￥", "").replace("¥", "").replace(",", "").strip()
            try:
                amount = float(amt_str)
            except ValueError:
                amount = 0.0
            i += 1
        else:
            continue

        results.append((txn_date, description, amount))

    return results


def summarize_statements(statements: list[Statement]) -> Summary:
    if not statements:
        return Summary(statements=[], total_spending=0, total_refund=0, spending_count=0, refund_count=0, merchant_totals={})

    all_txns: list[tuple[str, str, str, float]] = []
    for stmt in statements:
        for txn in stmt.transactions:
            all_txns.append((stmt.period, txn.date, txn.description, txn.amount))

    spending = [amt for _, _, _, amt in all_txns if amt > 0]
    refunds = [abs(amt) for _, _, _, amt in all_txns if amt < 0]

    merchant_totals: dict[str, float] = {}
    for _, _, desc, amt in all_txns:
        if "信用卡还款" in desc:
            continue
        merchant = _normalize_merchant(desc)
        merchant_totals[merchant] = merchant_totals.get(merchant, 0) + amt

    return Summary(
        statements=statements,
        total_spending=sum(spending),
        total_refund=sum(refunds),
        spending_count=len(spending),
        refund_count=len(refunds),
        merchant_totals=merchant_totals,
    )


def _normalize_merchant(desc: str) -> str:
    # Strip common prefixes
    for prefix in ["支付宝-", "财付通-", "微信支付-", "银联-"]:
        if desc.startswith(prefix):
            return desc[len(prefix) :]
    return desc
