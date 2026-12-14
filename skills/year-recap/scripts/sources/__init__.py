"""Источники истории. Новый источник = новый модуль с NAME, TITLE, detect() и read(paths) + строка в ALL."""
from . import claude_code, claude_cowork, codex, chat_export
ALL = [claude_code, claude_cowork, codex, chat_export]
