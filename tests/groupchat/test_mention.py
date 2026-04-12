"""Tests for @mention parsing in group chat messages."""
import pytest
from eeagentforge.groupchat.mention import parse_mentions


def test_single_mention():
    assert parse_mentions("hello @agent-a") == ["agent-a"]


def test_multiple_mentions():
    assert parse_mentions("@agent-a please help @agent-b") == ["agent-a", "agent-b"]


def test_all_mention():
    assert parse_mentions("@all please respond") == ["all"]


def test_no_mentions():
    assert parse_mentions("hello everyone") == []


def test_underscore_in_agent_id():
    assert parse_mentions("@my_agent_v2 run") == ["my_agent_v2"]


def test_mention_at_start():
    assert parse_mentions("@researcher find data") == ["researcher"]


def test_deduplication():
    assert parse_mentions("@agent-a and @agent-a again") == ["agent-a"]


def test_empty_string():
    assert parse_mentions("") == []
