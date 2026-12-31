"""Telegram bot for Marie's smart inbox (Skullgirls Marie persona, English UI)."""

from __future__ import annotations

import asyncio
import html
import logging
import os
import re
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from telegram import (
    BotCommand,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    MenuButtonCommands,
    Update,
)
from telegram.constants import ParseMode
from telegram.error import BadRequest
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

import marie_quotes as mq
from classifier import classify_item
from database import (
    UPLOADS_DIR,
    VALID_CATEGORIES,
    count_items,
    delete_item,
    get_category_counts,
    get_item_by_id,
    init_db,
    insert_item,
    list_items,
    update_item_category,
)

load_dotenv()

logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)

# Silence verbose httpx traces to keep logs clean on Raspberry Pi.
logging.getLogger("httpx").setLevel(logging.WARNING)

# Simple HTTP/HTTPS or www. URL detector.
URL_PATTERN = re.compile(r"(?:https?://\S+|www\.\S+)", re.IGNORECASE)

PAGE_SIZE = 5

CATEGORY_LABELS = {
    "music": "🎵 Music",
    "todo": "✅ To-Do",
    "shopping": "🛒 Shopping",
    "general": "📝 General",
    "unclassified": "📥 Unclassified",
}

CATEGORY_SHORT_ICONS = {
    "music": "🎵",
    "todo": "✅",
    "shopping": "🛒",
    "general": "📝",
    "unclassified": "📥",
}

TYPE_LABELS = {
    "text": "Text",
    "link": "Link",
    "image": "Image",
}

# Registered Telegram slash commands (English only; displayed automatically on '/').
BOT_COMMANDS = [
    BotCommand("start", "Awaken Marie & open main options"),
    BotCommand("inbox", "Browse all entries in the archive"),
    BotCommand("music", "View Music or save text to Music"),
    BotCommand("todo", "View To-Do or save text to To-Do"),
    BotCommand("shopping", "View Shopping or save text to Shopping"),
    BotCommand("general", "View General or save text to General"),
    BotCommand("unclassified", "Sort unclassified entries"),
    BotCommand("search", "Search entries (English or Spanish)"),
    BotCommand("stats", "View ledger counts by category"),
    BotCommand("quote", "Summon a line from Marie"),
    BotCommand("help", "Show all commands & shortcuts"),
]


def _load_config() -> tuple[str, int]:
    """Read and validate required environment variables to launch the bot."""
    token = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
    raw_user_id = os.getenv("TELEGRAM_USER_ID", "").strip()

    if not token:
        raise RuntimeError(
            "Missing TELEGRAM_BOT_TOKEN in .env. Check .env.example."
        )

    if not raw_user_id:
        raise RuntimeError(
            "Missing TELEGRAM_USER_ID in .env. Check .env.example."
        )

    try:
        user_id = int(raw_user_id)
    except ValueError as exc:
        raise RuntimeError(
            "TELEGRAM_USER_ID must be an integer (e.g. 123456789)."
        ) from exc

    return token, user_id


def _is_authorized(update: Update, allowed_user_id: int) -> bool:
    """Verify the interacting Telegram user matches TELEGRAM_USER_ID."""
    user = update.effective_user
    if user is None or user.id != allowed_user_id:
        logger.warning(
            "Ignored unauthorized access from user: %s",
            user.id if user else "unknown",
        )
        return False
    return True


def _detect_text_type(text: str) -> str:
    """Return 'link' if text contains a URL, otherwise 'text'."""
    return "link" if URL_PATTERN.search(text) else "text"


def _build_unique_image_path(extension: str = ".jpg") -> Path:
    """Generate a unique destination inside `data/uploads/` for a downloaded image."""
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    ext = extension if extension.startswith(".") else f".{extension}"
    filename = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:8]}{ext}"
    return UPLOADS_DIR / filename


def _resolve_safe_upload_path(raw_image_path: str | None) -> Path | None:
    """Safely resolve an upload path strictly inside `UPLOADS_DIR`."""
    if not raw_image_path:
        return None
    uploads_root = UPLOADS_DIR.resolve()
    raw_path = Path(raw_image_path)
    candidate = raw_path.resolve()
    try:
        candidate.relative_to(uploads_root)
    except ValueError:
        candidate = (uploads_root / raw_path.name).resolve()
        try:
            candidate.relative_to(uploads_root)
        except ValueError:
            return None
    return candidate if candidate.is_file() else None


def _remove_upload_file_if_exists(raw_image_path: str | None) -> None:
    """Delete an associated image file if it lives safely inside `UPLOADS_DIR`."""
    safe_path = _resolve_safe_upload_path(raw_image_path)
    if safe_path is not None:
        try:
            safe_path.unlink()
        except OSError as exc:
            logger.warning("Failed to delete image file %s: %s", safe_path, exc)


def _format_date(iso_str: str | None) -> str:
    """Format an ISO timestamp into a concise English string."""
    if not iso_str:
        return "Unknown date"
    try:
        dt = datetime.fromisoformat(iso_str)
        return dt.strftime("%b %d, %Y %H:%M")
    except ValueError:
        return iso_str.replace("T", " ")[:16]


def _truncate(text: str, limit: int = 34) -> str:
    """Truncate button labels neatly."""
    clean = " ".join(text.split())
    if len(clean) <= limit:
        return clean
    return clean[: limit - 1].rstrip() + "…"


def _encode_scope_label(scope: str) -> str:
    return "All Entries" if scope == "all" else CATEGORY_LABELS.get(scope, scope.title())


def _build_main_menu_keyboard() -> InlineKeyboardMarkup:
    """Main interactive navigation keyboard mirroring the slash commands."""
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("📥 Inbox (All)", callback_data="l:all:0"),
                InlineKeyboardButton("❔ Unclassified", callback_data="l:unclassified:0"),
            ],
            [
                InlineKeyboardButton("🎵 Music", callback_data="l:music:0"),
                InlineKeyboardButton("✅ To-Do", callback_data="l:todo:0"),
            ],
            [
                InlineKeyboardButton("🛒 Shopping", callback_data="l:shopping:0"),
                InlineKeyboardButton("📝 General", callback_data="l:general:0"),
            ],
            [
                InlineKeyboardButton("📊 Stats", callback_data="m:stats"),
                InlineKeyboardButton("💀 Quote", callback_data="m:quote"),
                InlineKeyboardButton("❓ Help", callback_data="m:help"),
            ],
        ]
    )


def _build_classification_keyboard(item_id: int) -> InlineKeyboardMarkup:
    """Build inline buttons to manually classify a newly saved entry."""
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("🎵 Music", callback_data=f"cat:{item_id}:music"),
                InlineKeyboardButton("✅ To-Do", callback_data=f"cat:{item_id}:todo"),
            ],
            [
                InlineKeyboardButton(
                    "🛒 Shopping", callback_data=f"cat:{item_id}:shopping"
                ),
                InlineKeyboardButton(
                    "📝 General", callback_data=f"cat:{item_id}:general"
                ),
            ],
            [
                InlineKeyboardButton(
                    "📥 Leave Unclassified",
                    callback_data=f"cat:{item_id}:unclassified",
                ),
                InlineKeyboardButton(
                    "🗑 Delete",
                    callback_data=f"d:{item_id}:unclassified:0",
                ),
            ],
        ]
    )


def _build_list_view(
    scope: str,
    page: int = 0,
    search_query: str | None = None,
) -> tuple[str, InlineKeyboardMarkup]:
    """Render a paginated list of items and its inline keyboard."""
    category_filter = None if scope == "all" else scope
    total = count_items(category=category_filter, search=search_query)
    total_pages = max(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
    page = max(0, min(page, total_pages - 1))
    offset = page * PAGE_SIZE

    items = list_items(
        category=category_filter,
        search=search_query,
        limit=PAGE_SIZE,
        offset=offset,
    )

    if search_query:
        heading = f"🔎 <b>Search Results</b> — <code>{html.escape(search_query)}</code>"
        intro = mq.pick_search_header() if items else mq.pick_list_empty()
    else:
        heading = f"<b>{html.escape(_encode_scope_label(scope))}</b>"
        intro = mq.pick_list_header() if items else mq.pick_list_empty()

    lines = [
        heading,
        f"<i>{html.escape(intro)}</i>",
        "",
    ]

    rows: list[list[InlineKeyboardButton]] = []

    if items:
        count_note = f"{total} item" if total == 1 else f"{total} items"
        lines.append(f"Showing page <b>{page + 1}/{total_pages}</b> ({count_note})")
        lines.append("")
        for item in items:
            icon = CATEGORY_SHORT_ICONS.get(item["category"], "📄")
            title = item["short_title"] or f"Item #{item['id']}"
            type_label = TYPE_LABELS.get(item["type"], item["type"])
            lines.append(
                f"{icon} <b>#{item['id']}</b> — {html.escape(title)} <i>({html.escape(type_label)})</i>"
            )
            btn_scope = scope if not search_query else "all"
            rows.append(
                [
                    InlineKeyboardButton(
                        f"{icon} #{item['id']} · {_truncate(title, 30)}",
                        callback_data=f"v:{item['id']}:{btn_scope}:{page}",
                    )
                ]
            )
    else:
        lines.append("Send any text, link, or image—in English or Spanish—to archive it.")

    # Pagination controls (disabled for search view where callback_data shouldn't carry arbitrary text)
    if not search_query and total_pages > 1:
        nav_row: list[InlineKeyboardButton] = []
        if page > 0:
            nav_row.append(
                InlineKeyboardButton("⬅️ Prev", callback_data=f"l:{scope}:{page - 1}")
            )
        nav_row.append(
            InlineKeyboardButton(f"{page + 1}/{total_pages}", callback_data="noop")
        )
        if page < total_pages - 1:
            nav_row.append(
                InlineKeyboardButton("Next ➡️", callback_data=f"l:{scope}:{page + 1}")
            )
        rows.append(nav_row)

    # Compact category switch bar
    filter_buttons = [
        ("all", "All"),
        ("music", "🎵"),
        ("todo", "✅"),
        ("shopping", "🛒"),
        ("general", "📝"),
        ("unclassified", "📥"),
    ]
    rows.append(
        [
            InlineKeyboardButton(
                f"• {label} •" if key == scope and not search_query else label,
                callback_data=f"l:{key}:0",
            )
            for key, label in filter_buttons
        ]
    )
    rows.append(
        [
            InlineKeyboardButton("🏠 Menu", callback_data="m:home"),
            InlineKeyboardButton("📊 Stats", callback_data="m:stats"),
        ]
    )

    return "\n".join(lines), InlineKeyboardMarkup(rows)


def _build_item_detail_view(
    item: dict[str, Any],
    scope: str = "all",
    page: int = 0,
) -> tuple[str, InlineKeyboardMarkup]:
    """Render detailed metadata and management controls for one item."""
    item_id = item["id"]
    cat = item["category"]
    cat_label = CATEGORY_LABELS.get(cat, cat)
    type_label = TYPE_LABELS.get(item["type"], item["type"])
    title = item["short_title"] or f"Item #{item_id}"
    summary = (item["summary"] or "").strip()
    content = (item["content"] or "").strip()
    created_at = _format_date(item.get("created_at"))

    lines = [
        f"<b>#{item_id} · {html.escape(title)}</b>",
        f"<b>Vault:</b> {html.escape(cat_label)}  |  <b>Type:</b> {html.escape(type_label)}",
        f"<b>Archived:</b> {html.escape(created_at)}",
    ]

    if summary:
        lines.extend(["", f"<b>Summary:</b> {html.escape(summary)}"])

    if content and content != summary:
        preview = content if len(content) <= 1200 else content[:1197].rstrip() + "..."
        lines.extend(["", f"<b>Content:</b>\n{html.escape(preview)}"])

    lines.extend(["", f"<i>{html.escape(mq.pick_choose_folder())}</i>"])

    rows: list[list[InlineKeyboardButton]] = []

    if item.get("image_path") and _resolve_safe_upload_path(item.get("image_path")):
        rows.append(
            [InlineKeyboardButton("🖼 View Image", callback_data=f"i:{item_id}")]
        )

    cat_buttons = [
        ("music", "🎵 Music"),
        ("todo", "✅ To-Do"),
        ("shopping", "🛒 Shopping"),
        ("general", "📝 General"),
        ("unclassified", "📥 Unclassified"),
    ]
    row1 = [
        InlineKeyboardButton(
            f"✓ {label}" if key == cat else label,
            callback_data=f"cs:{item_id}:{key}:{scope}:{page}",
        )
        for key, label in cat_buttons[:2]
    ]
    row2 = [
        InlineKeyboardButton(
            f"✓ {label}" if key == cat else label,
            callback_data=f"cs:{item_id}:{key}:{scope}:{page}",
        )
        for key, label in cat_buttons[2:4]
    ]
    row3 = [
        InlineKeyboardButton(
            f"✓ {cat_buttons[4][1]}" if cat == "unclassified" else cat_buttons[4][1],
            callback_data=f"cs:{item_id}:unclassified:{scope}:{page}",
        ),
        InlineKeyboardButton(
            "🗑 Delete",
            callback_data=f"d:{item_id}:{scope}:{page}",
        ),
    ]
    rows.extend([row1, row2, row3])
    rows.append(
        [
            InlineKeyboardButton("⬅️ Back to List", callback_data=f"l:{scope}:{page}"),
            InlineKeyboardButton("🏠 Menu", callback_data="m:home"),
        ]
    )

    return "\n".join(lines), InlineKeyboardMarkup(rows)


def _build_stats_view() -> tuple[str, InlineKeyboardMarkup]:
    """Build the ledger count summary view for `/stats`."""
    counts = get_category_counts()
    total = sum(counts.values())

    lines = [
        "📊 <b>Catacomb Ledger</b>",
        f"<i>{html.escape(mq.pick_stats_header())}</i>",
        "",
    ]
    for cat in VALID_CATEGORIES:
        label = CATEGORY_LABELS.get(cat, cat.title())
        lines.append(f"• {html.escape(label)}: <b>{counts.get(cat, 0)}</b>")

    lines.extend(["", f"<b>Total archived entries:</b> {total}"])

    keyboard = _build_main_menu_keyboard()
    return "\n".join(lines), keyboard


def _build_welcome_text() -> str:
    return (
        f"💀 <b>Marie's Archive</b>\n"
        f"<i>{html.escape(mq.pick_welcome())}</i>\n\n"
        "Send any text, link, or image—in <b>English or Spanish</b>—and I will sort it into your inbox.\n"
        "Use <code>/</code> at any time to reveal every command and option.\n\n"
        "<b>Quick Shortcuts (English only):</b>\n"
        "• <code>#music</code>, <code>#todo</code>, <code>#shopping</code>, <code>#general</code>\n"
        "• <code>spotify.com</code> links → Music"
    )


def _build_help_text() -> str:
    return (
        f"📜 <b>Commands &amp; Rites</b>\n"
        f"<i>{html.escape(mq.pick_help_intro())}</i>\n\n"
        "<b>Slash Commands (English only):</b>\n"
        "• /start — Main menu &amp; quick options\n"
        "• /inbox — Browse all archived entries\n"
        "• /music <i>[text]</i> — Browse or save directly to Music\n"
        "• /todo <i>[text]</i> — Browse or save directly to To-Do\n"
        "• /shopping <i>[text]</i> — Browse or save directly to Shopping\n"
        "• /general <i>[text]</i> — Browse or save directly to General\n"
        "• /unclassified — Sort pending entries\n"
        "• /search <i>&lt;word&gt;</i> — Search (English or Spanish)\n"
        "• /stats — View ledger counts by category\n"
        "• /quote — Hear a phrase from Marie\n"
        "• /help — Show this guide\n\n"
        "<b>Manual Hashtag Shortcuts (no AI):</b>\n"
        "• <code>#music</code> ... | <code>#todo</code> ... | <code>#shopping</code> ... | <code>#general</code> ...\n"
        "• Links from <code>spotify.com</code> → Music\n\n"
        "<i>Note: Commands must be in English, while notes, captions, and searches may be in English or Spanish.</i>"
    )


def _build_quote_view() -> tuple[str, InlineKeyboardMarkup]:
    text = f"💀 <i>\"{html.escape(mq.pick_quote())}\"</i>\n— <b>Marie</b>"
    markup = InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton("💀 Another Quote", callback_data="m:quote"),
                InlineKeyboardButton("🏠 Menu", callback_data="m:home"),
            ]
        ]
    )
    return text, markup


async def _safe_edit_message(
    query: Any,
    text: str,
    reply_markup: InlineKeyboardMarkup | None = None,
) -> None:
    """Edit a callback query message while ignoring redundant no-op edits."""
    try:
        await query.edit_message_text(
            text,
            parse_mode=ParseMode.HTML,
            reply_markup=reply_markup,
        )
    except BadRequest as exc:
        if "Message is not modified" not in str(exc):
            raise


async def _process_and_reply(
    update: Update,
    item_type: str,
    text: str,
    image_path: str | None = None,
) -> None:
    """Classify an item, store it in SQLite, and reply in Marie's voice."""
    message = update.effective_message
    if message is None:
        return

    # Run the classifier off the event loop so the bot remains responsive.
    result = await asyncio.to_thread(classify_item, text, image_path)

    clean_content = result["clean_content"]
    category = result["category"]
    short_title = result["short_title"]
    summary = result["summary"]
    confidence = result["confidence"]

    is_captionless_image = item_type == "image" and not clean_content.strip()
    needs_confirmation = (
        confidence != "high"
        or category == "unclassified"
        or is_captionless_image
    )

    if needs_confirmation:
        category = "unclassified"

    item_id = insert_item(
        item_type=item_type,
        content=clean_content,
        category=category,
        short_title=short_title,
        summary=summary,
        image_path=image_path,
    )

    title_html = html.escape(short_title)
    summary_html = html.escape(summary)

    if not needs_confirmation:
        label = CATEGORY_LABELS.get(category, category)
        flavor = html.escape(mq.pick_saved_confirmed(category))
        markup = InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton(
                        f"🔎 Open #{item_id}",
                        callback_data=f"v:{item_id}:{category}:0",
                    ),
                    InlineKeyboardButton(
                        "🏠 Menu",
                        callback_data="m:home",
                    ),
                ]
            ]
        )
        await message.reply_text(
            f"<i>{flavor}</i>\n\n"
            f"<b>Saved to:</b> {html.escape(label)} (<b>#{item_id}</b>)\n"
            f"<b>Title:</b> {title_html}",
            parse_mode=ParseMode.HTML,
            reply_markup=markup,
        )
        return

    reason_line = (
        mq.pick_saved_image_no_text()
        if is_captionless_image
        else mq.pick_saved_unclassified()
    )
    prompt_line = mq.pick_choose_folder()

    response_text = (
        f"📥 Saved to <b>Unclassified</b> (<b>#{item_id}</b>)\n"
        f"<i>{html.escape(reason_line)}</i>\n\n"
        f"<b>Title:</b> {title_html}\n"
        f"<b>Summary:</b> {summary_html}\n\n"
        f"{html.escape(prompt_line)}"
    )
    await message.reply_text(
        response_text,
        parse_mode=ParseMode.HTML,
        reply_markup=_build_classification_keyboard(item_id),
    )


async def handle_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Welcome message with quick interactive options."""
    allowed_user_id: int = context.bot_data["allowed_user_id"]
    if not _is_authorized(update, allowed_user_id) or update.effective_message is None:
        return

    await update.effective_message.reply_text(
        _build_welcome_text(),
        parse_mode=ParseMode.HTML,
        reply_markup=_build_main_menu_keyboard(),
    )


async def handle_help(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Display full command reference and shortcuts."""
    allowed_user_id: int = context.bot_data["allowed_user_id"]
    if not _is_authorized(update, allowed_user_id) or update.effective_message is None:
        return

    await update.effective_message.reply_text(
        _build_help_text(),
        parse_mode=ParseMode.HTML,
        reply_markup=_build_main_menu_keyboard(),
    )


async def handle_inbox(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show paginated list of all entries."""
    allowed_user_id: int = context.bot_data["allowed_user_id"]
    if not _is_authorized(update, allowed_user_id) or update.effective_message is None:
        return

    text, markup = _build_list_view("all", page=0)
    await update.effective_message.reply_text(
        text,
        parse_mode=ParseMode.HTML,
        reply_markup=markup,
    )


async def _handle_category_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
    category: str,
) -> None:
    """Dual-purpose handler: list category entries, or save text directly if args are given."""
    allowed_user_id: int = context.bot_data["allowed_user_id"]
    if not _is_authorized(update, allowed_user_id) or update.effective_message is None:
        return

    payload = " ".join(context.args or []).strip()
    if payload and category != "unclassified":
        # Direct save via slash command while accepting Spanish or English text.
        item_type = _detect_text_type(payload)
        await _process_and_reply(
            update,
            item_type=item_type,
            text=f"#{category} {payload}",
        )
        return

    text, markup = _build_list_view(category, page=0)
    await update.effective_message.reply_text(
        text,
        parse_mode=ParseMode.HTML,
        reply_markup=markup,
    )


async def handle_music(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _handle_category_command(update, context, "music")


async def handle_todo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _handle_category_command(update, context, "todo")


async def handle_shopping(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _handle_category_command(update, context, "shopping")


async def handle_general(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _handle_category_command(update, context, "general")


async def handle_unclassified(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await _handle_category_command(update, context, "unclassified")


async def handle_search(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Search archived items by keyword (English or Spanish)."""
    allowed_user_id: int = context.bot_data["allowed_user_id"]
    if not _is_authorized(update, allowed_user_id) or update.effective_message is None:
        return

    query_text = " ".join(context.args or []).strip()
    if not query_text:
        await update.effective_message.reply_text(
            f"🔎 <i>{html.escape(mq.pick_search_prompt())}</i>",
            parse_mode=ParseMode.HTML,
            reply_markup=_build_main_menu_keyboard(),
        )
        return

    text, markup = _build_list_view("all", page=0, search_query=query_text)
    await update.effective_message.reply_text(
        text,
        parse_mode=ParseMode.HTML,
        reply_markup=markup,
    )


async def handle_stats(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Show counts per category."""
    allowed_user_id: int = context.bot_data["allowed_user_id"]
    if not _is_authorized(update, allowed_user_id) or update.effective_message is None:
        return

    text, markup = _build_stats_view()
    await update.effective_message.reply_text(
        text,
        parse_mode=ParseMode.HTML,
        reply_markup=markup,
    )


async def handle_quote(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Send a random standalone Marie quote."""
    allowed_user_id: int = context.bot_data["allowed_user_id"]
    if not _is_authorized(update, allowed_user_id) or update.effective_message is None:
        return

    text, markup = _build_quote_view()
    await update.effective_message.reply_text(
        text,
        parse_mode=ParseMode.HTML,
        reply_markup=markup,
    )


async def handle_unknown_command(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Reject unknown (including non-English) slash commands in Marie's voice."""
    allowed_user_id: int = context.bot_data["allowed_user_id"]
    if not _is_authorized(update, allowed_user_id) or update.effective_message is None:
        return

    await update.effective_message.reply_text(
        f"<i>{html.escape(mq.pick_unknown_command())}</i>",
        parse_mode=ParseMode.HTML,
        reply_markup=_build_main_menu_keyboard(),
    )


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Handle plain text and link messages (English or Spanish accepted)."""
    allowed_user_id: int = context.bot_data["allowed_user_id"]
    if not _is_authorized(update, allowed_user_id):
        return

    message = update.effective_message
    if message is None or not message.text:
        return

    text = message.text.strip()
    item_type = _detect_text_type(text)
    await _process_and_reply(update, item_type=item_type, text=text)


async def handle_photo(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Download uploaded photos or image documents and classify them."""
    allowed_user_id: int = context.bot_data["allowed_user_id"]
    if not _is_authorized(update, allowed_user_id):
        return

    message = update.effective_message
    if message is None:
        return

    try:
        if message.photo:
            telegram_file = await message.photo[-1].get_file()
            extension = ".jpg"
        elif (
            message.document
            and message.document.mime_type
            and message.document.mime_type.startswith("image/")
        ):
            telegram_file = await message.document.get_file()
            extension = Path(message.document.file_name or "").suffix or ".jpg"
        else:
            return

        image_path = _build_unique_image_path(extension)
        await telegram_file.download_to_drive(custom_path=str(image_path))
    except Exception as exc:
        logger.exception("Failed to download image from Telegram: %s", exc)
        await message.reply_text(
            f"<i>{html.escape(mq.pick_error_download_image())}</i>",
            parse_mode=ParseMode.HTML,
        )
        return

    caption = (message.caption or "").strip()
    await _process_and_reply(
        update,
        item_type="image",
        text=caption,
        image_path=str(image_path),
    )


async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    """Central router for inline keyboard interactions."""
    allowed_user_id: int = context.bot_data["allowed_user_id"]
    query = update.callback_query
    if query is None:
        return

    if not _is_authorized(update, allowed_user_id):
        await query.answer()
        return

    data = query.data or ""
    if data == "noop":
        await query.answer()
        return

    parts = data.split(":")
    action = parts[0]

    # Navigation shortcuts: m:home | m:stats | m:quote | m:help
    if action == "m" and len(parts) == 2:
        sub = parts[1]
        await query.answer()
        if sub == "home":
            await _safe_edit_message(
                query, _build_welcome_text(), _build_main_menu_keyboard()
            )
        elif sub == "stats":
            text, markup = _build_stats_view()
            await _safe_edit_message(query, text, markup)
        elif sub == "quote":
            text, markup = _build_quote_view()
            await _safe_edit_message(query, text, markup)
        elif sub == "help":
            await _safe_edit_message(
                query, _build_help_text(), _build_main_menu_keyboard()
            )
        else:
            await query.answer(mq.pick_error_invalid_action(), show_alert=True)
        return

    # Paginated list view: l:<scope>:<page>
    if action == "l" and len(parts) == 3:
        scope = parts[1]
        if scope != "all" and scope not in VALID_CATEGORIES:
            await query.answer(mq.pick_error_invalid_action(), show_alert=True)
            return
        try:
            page = int(parts[2])
        except ValueError:
            page = 0
        await query.answer()
        text, markup = _build_list_view(scope, page=page)
        await _safe_edit_message(query, text, markup)
        return

    # Item detail view: v:<id>:<scope>:<page>
    if action == "v" and len(parts) == 4:
        try:
            item_id = int(parts[1])
            page = int(parts[3])
        except ValueError:
            await query.answer(mq.pick_error_invalid_action(), show_alert=True)
            return
        scope = parts[2] if parts[2] == "all" or parts[2] in VALID_CATEGORIES else "all"
        item = get_item_by_id(item_id)
        if item is None:
            await query.answer(mq.pick_error_not_found(), show_alert=True)
            return
        await query.answer()
        text, markup = _build_item_detail_view(item, scope=scope, page=page)
        await _safe_edit_message(query, text, markup)
        return

    # Immediate classification from newly saved prompt: cat:<id>:<category>
    if action == "cat" and len(parts) == 3:
        _, raw_item_id, category = parts
        if category not in VALID_CATEGORIES:
            await query.answer(mq.pick_error_invalid_action(), show_alert=True)
            return
        try:
            item_id = int(raw_item_id)
        except ValueError:
            await query.answer(mq.pick_error_invalid_action(), show_alert=True)
            return

        if not update_item_category(item_id, category):
            await query.answer(mq.pick_error_not_found(), show_alert=True)
            return

        item = get_item_by_id(item_id)
        title = item["short_title"] if item else f"Item #{item_id}"
        label = CATEGORY_LABELS.get(category, category)
        flavor = mq.pick_category_updated()

        await query.answer("Vault updated.")
        markup = InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton(
                        f"🔎 Open #{item_id}",
                        callback_data=f"v:{item_id}:{category}:0",
                    ),
                    InlineKeyboardButton("🏠 Menu", callback_data="m:home"),
                ]
            ]
        )
        await _safe_edit_message(
            query,
            f"<i>{html.escape(flavor)}</i>\n\n"
            f"<b>Moved to:</b> {html.escape(label)} (<b>#{item_id}</b>)\n"
            f"<b>Title:</b> {html.escape(title)}",
            markup,
        )
        return

    # Category reassignment from detail view: cs:<id>:<category>:<scope>:<page>
    if action == "cs" and len(parts) == 5:
        try:
            item_id = int(parts[1])
            page = int(parts[4])
        except ValueError:
            await query.answer(mq.pick_error_invalid_action(), show_alert=True)
            return
        category = parts[2]
        scope = parts[3] if parts[3] == "all" or parts[3] in VALID_CATEGORIES else "all"
        if category not in VALID_CATEGORIES:
            await query.answer(mq.pick_error_invalid_action(), show_alert=True)
            return

        if not update_item_category(item_id, category):
            await query.answer(mq.pick_error_not_found(), show_alert=True)
            return

        item = get_item_by_id(item_id)
        if item is None:
            await query.answer(mq.pick_error_not_found(), show_alert=True)
            return

        await query.answer(mq.pick_category_updated()[:180])
        text, markup = _build_item_detail_view(item, scope=scope, page=page)
        await _safe_edit_message(query, text, markup)
        return

    # Send stored image photo: i:<id>
    if action == "i" and len(parts) == 2:
        try:
            item_id = int(parts[1])
        except ValueError:
            await query.answer(mq.pick_error_invalid_action(), show_alert=True)
            return

        item = get_item_by_id(item_id)
        if item is None:
            await query.answer(mq.pick_error_not_found(), show_alert=True)
            return

        safe_path = _resolve_safe_upload_path(item.get("image_path"))
        if safe_path is None:
            await query.answer(mq.pick_error_not_found(), show_alert=True)
            return

        await query.answer()
        caption = f"#{item_id} · {item.get('short_title') or 'Archived image'}"
        if query.message is not None:
            with safe_path.open("rb") as photo_file:
                await query.message.reply_photo(photo=photo_file, caption=caption[:1000])
        return

    # Delete confirmation prompt: d:<id>:<scope>:<page>
    if action == "d" and len(parts) == 4:
        try:
            item_id = int(parts[1])
            page = int(parts[3])
        except ValueError:
            await query.answer(mq.pick_error_invalid_action(), show_alert=True)
            return
        scope = parts[2] if parts[2] == "all" or parts[2] in VALID_CATEGORIES else "all"
        item = get_item_by_id(item_id)
        if item is None:
            await query.answer(mq.pick_error_not_found(), show_alert=True)
            return

        title = item["short_title"] or f"Item #{item_id}"
        await query.answer()
        markup = InlineKeyboardMarkup(
            [
                [
                    InlineKeyboardButton(
                        "🔥 Confirm Delete",
                        callback_data=f"dx:{item_id}:{scope}:{page}",
                    ),
                    InlineKeyboardButton(
                        "↩️ Cancel",
                        callback_data=f"v:{item_id}:{scope}:{page}",
                    ),
                ]
            ]
        )
        await _safe_edit_message(
            query,
            f"🗑 <b>Purge #{item_id} — {html.escape(title)}</b>\n\n"
            f"<i>{html.escape(mq.pick_delete_confirm())}</i>",
            markup,
        )
        return

    # Execute deletion: dx:<id>:<scope>:<page>
    if action == "dx" and len(parts) == 4:
        try:
            item_id = int(parts[1])
            page = int(parts[3])
        except ValueError:
            await query.answer(mq.pick_error_invalid_action(), show_alert=True)
            return
        scope = parts[2] if parts[2] == "all" or parts[2] in VALID_CATEGORIES else "all"
        item = get_item_by_id(item_id)
        if item is None:
            await query.answer(mq.pick_error_not_found(), show_alert=True)
            return

        if not delete_item(item_id):
            await query.answer(mq.pick_error_not_found(), show_alert=True)
            return

        _remove_upload_file_if_exists(item.get("image_path"))
        purged_line = mq.pick_item_deleted()
        await query.answer("Entry purged.")
        list_text, list_markup = _build_list_view(scope, page=page)
        await _safe_edit_message(
            query,
            f"<i>{html.escape(purged_line)}</i>\n\n{list_text}",
            list_markup,
        )
        return

    await query.answer(mq.pick_error_invalid_action(), show_alert=True)


async def post_init(application: Application) -> None:
    """Register English slash commands so typing '/' displays every option."""
    await application.bot.set_my_commands(BOT_COMMANDS)
    try:
        await application.bot.set_chat_menu_button(menu_button=MenuButtonCommands())
    except Exception as exc:
        logger.warning("Could not update chat menu button: %s", exc)
    logger.info("Registered %d Telegram slash commands.", len(BOT_COMMANDS))


def main() -> None:
    """Bot entry point."""
    token, allowed_user_id = _load_config()
    init_db()

    application = (
        Application.builder()
        .token(token)
        .post_init(post_init)
        .build()
    )
    application.bot_data["allowed_user_id"] = allowed_user_id

    user_filter = filters.User(user_id=allowed_user_id)

    application.add_handler(CommandHandler("start", handle_start, filters=user_filter))
    application.add_handler(CommandHandler("help", handle_help, filters=user_filter))
    application.add_handler(CommandHandler("inbox", handle_inbox, filters=user_filter))
    application.add_handler(CommandHandler("music", handle_music, filters=user_filter))
    application.add_handler(CommandHandler("todo", handle_todo, filters=user_filter))
    application.add_handler(
        CommandHandler("shopping", handle_shopping, filters=user_filter)
    )
    application.add_handler(
        CommandHandler("general", handle_general, filters=user_filter)
    )
    application.add_handler(
        CommandHandler("unclassified", handle_unclassified, filters=user_filter)
    )
    application.add_handler(
        CommandHandler("search", handle_search, filters=user_filter)
    )
    application.add_handler(CommandHandler("stats", handle_stats, filters=user_filter))
    application.add_handler(CommandHandler("quote", handle_quote, filters=user_filter))

    # Any unrecognized slash command (including Spanish ones) gets a Marie reminder.
    application.add_handler(
        MessageHandler(user_filter & filters.COMMAND, handle_unknown_command)
    )

    application.add_handler(
        MessageHandler(user_filter & filters.TEXT & ~filters.COMMAND, handle_text)
    )
    application.add_handler(
        MessageHandler(
            user_filter & (filters.PHOTO | filters.Document.IMAGE),
            handle_photo,
        )
    )
    application.add_handler(CallbackQueryHandler(handle_callback))

    logger.info("Marie's bot started. Listening only to user ID %s.", allowed_user_id)
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
