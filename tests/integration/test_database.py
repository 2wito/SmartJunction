import pytest

from smart_junctions.shared.database import connect, transaction


@pytest.fixture
def items(db_path):
    connection = connect(db_path)
    connection.execute("CREATE TABLE items (value TEXT)")
    yield connection
    connection.close()


def count(connection) -> int:
    return connection.execute("SELECT count(*) FROM items").fetchone()[0]


def test_transaction_commits_so_other_connections_see_it(items, db_path):
    with transaction(items):
        items.execute("INSERT INTO items VALUES ('a')")

    other = connect(db_path)
    try:
        assert count(other) == 1
    finally:
        other.close()


def test_transaction_rolls_back_everything_on_error(items):
    with pytest.raises(RuntimeError):
        with transaction(items):
            items.execute("INSERT INTO items VALUES ('a')")
            raise RuntimeError("boom")

    assert count(items) == 0
    assert not items.in_transaction


def test_foreign_keys_are_enforced(items):
    assert items.execute("PRAGMA foreign_keys").fetchone()[0] == 1
