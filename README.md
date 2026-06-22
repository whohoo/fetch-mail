# fetch-mail

获取 QQ 邮件，搜索指定主题行，下载 PDF 附件，并读取其内容。

支持密码保护的 PDF（通过 PyMuPDF 解密）。

主要是统计信用卡账单有多少笔消费, 是否满足年费要求

## 前置条件

- Python 3.13
- [UV](https://docs.astral.sh/uv/) (`uv 0.11.18+`)

## 安装

```sh
uv venv
source .venv/bin/activate
uv sync
```

复制 `.env.example` 为 `.env` 并填入你的凭证：

```env
QQ_EMAIL=your_email@qq.com
QQ_AUTH_CODE=your_authorization_code      # QQ 邮箱授权码，不是密码
QQ_SEARCH_SUBJECT=月报                     # 搜索的主题关键词（留空则搜索全部）
PDF_PASSWORD=your_pdf_password             # 加密 PDF 的密码（可选）
QQ_SEARCH_SINCE=2026-06-01                 # 开始日期（可选，YYYY-MM-DD）
QQ_SEARCH_BEFORE=2026-07-01                # 结束日期（可选，YYYY-MM-DD）
QQ_SEARCH_FOLDERS=INBOX,其他文件夹          # 搜索的文件夹，逗号分隔（可选，默认 INBOX）
```

## 运行

```sh
python3 main.py
```

或在 VS Code 中按 `F5` 调试（`.vscode/launch.json` 自动加载 `.env`）。

## 工作原理

1. **IMAP 登录** — 通过 SSL 连接 `imap.qq.com:993`
2. **文件夹搜索** — 列出可用 IMAP 文件夹，匹配用户指定的文件夹名并跨文件夹搜索
3. **主题过滤** — 拉取日期范围内的所有邮件，然后在 Python 中按主题过滤（对于中文/带空格的 ASCII 主题，比 IMAP SUBJECT 更可靠）
4. **PDF 下载** — 遍历每封匹配邮件的 MIME 部分，将 `.pdf` 附件保存到临时文件
5. **解密与读取** — 检测 PDF 是否加密；如果是则使用配置的密码认证；通过 PyMuPDF (`fitz`) 提取全部文本

## 项目结构

```
fetch-mail/
├── main.py                  # 入口
├── .env.example             # 配置模板
├── pyproject.toml           # 项目元数据和依赖
├── app/
│   ├── __init__.py
│   ├── config.py            # 从环境变量读取配置
│   ├── mail_client.py       # IMAP 客户端：文件夹、搜索、附件下载
│   └── pdf_handler.py       # PDF 解密与文本提取
└── .vscode/
    └── launch.json          # VS Code 调试配置
```

## 已知限制

### QQ 邮箱 30 天 IMAP 拉取限制

默认情况下，QQ 邮箱限制 IMAP 只能访问**最近 30 天**的邮件。解除限制的方法：

1. 在浏览器中登录 [mail.qq.com](https://mail.qq.com)
2. 进入 **设置 → 账户 → POP3/IMAP/SMTP/Exchange/CardDAV/CalDAV 服务**
3. 找到**收取选项**，从"仅收取最近30天"改为**"收取全部的邮件"**
4. 保存更改并重启应用

这是服务端设置，适用于所有 IMAP 客户端，不限于此脚本。

## IMAP 文件夹说明（QQ 邮箱）

QQ 邮箱的 IMAP 只暴露有限数量的文件夹。`IMAP LIST` 列出的文件夹如下：

| 显示名称 | 可选为搜索目标 |
|---|---|
| `INBOX` | 是 |
| `其他文件夹` | 否（目录容器） |
| `Sent Messages` | 是 |
| `Drafts` | 是 |
| `Deleted Messages` | 是 |
| `Junk` | 是 |

`其他文件夹` 是一个容器，不能直接作为搜索目标。QQ 邮箱不通过 IMAP 暴露用户创建的子文件夹，因此所有邮件（包括在网页端移到自定义文件夹的邮件）仍然可以通过 `INBOX` 或标准系统文件夹访问。

## 依赖

| 库 | 用途 |
|---|---|
| `PyMuPDF` | PDF 解密 + 文本提取 |
| `python-dotenv` | 加载 `.env` 配置 |
| `rich` | 美化邮件列表表格 |
