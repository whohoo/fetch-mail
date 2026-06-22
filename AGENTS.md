# fetch-mail — AGENTS.md

## Project

Fetch QQ mail, search for specific subject lines, download PDF attachments, open
password-protected PDFs, and read their content.

## Stack

- **Python 3** (3.9.6 available on this system)
- **UV** (`uv 0.11.18`) for package management — never use `pip` directly

## Development Commands

```sh
uv venv                # create virtual environment
source .venv/bin/activate
uv add <package>       # add a dependency
uv sync                # sync lockfile
python3 main.py        # run
```

## Expected Dependencies (not yet added)

Use `uv add` for each when needed:

| Library | Purpose |
|---|---|
| `imaplib` (stdlib) or `smtplib` | connecting to QQ mail (IMAP) |
| `PyMuPDF` (`fitz`) or `pdfminer.six` | reading PDF content |
| `pikepdf` or `PyPDF2` | handling password-protected PDFs |
| `httpx` or `requests` | HTTP fallback (if needed) |

## Quirks

- QQ mail IMAP requires an **authorization code** (not the regular password).
- Password-protected PDFs: try `pikepdf` (supports decryption) before
  `PyMuPDF`.
- This project has no tests, linter, or formatter config yet — add them before
  the codebase grows.
