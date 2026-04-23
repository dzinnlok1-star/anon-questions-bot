"""FSM states used across handlers."""

from __future__ import annotations

from aiogram.fsm.state import State, StatesGroup


class AskStates(StatesGroup):
    waiting_text = State()


class ReplyStates(StatesGroup):
    waiting_reply = State()


class AdminStates(StatesGroup):
    waiting_broadcast = State()
    waiting_confirm = State()
