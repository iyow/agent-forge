import pytest
from eeagentforge.groupchat.store import GroupChatStore


@pytest.fixture
async def store(tmp_path):
    """Create a GroupChatStore backed by a temporary SQLite DB."""
    db_path = str(tmp_path / "test_groups.db")
    s = GroupChatStore(db_path)
    await s.initialize()
    yield s
    await s.close()
