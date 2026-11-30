import pytest
from aiomysql import DictCursor, IntegrityError


@pytest.fixture
def table(loop, connection, table_cleanup):
    async def f():
        cursor = await connection.cursor(DictCursor)
        sql = """CREATE TABLE bulkinsert (id INT(11), name CHAR(20),
                 age INT, height INT, PRIMARY KEY (id))"""
        await cursor.execute(sql)
    table_cleanup('bulkinsert')
    loop.run_until_complete(f())


@pytest.fixture
def assert_records(cursor):
    async def f(data):
        await cursor.execute(
            "SELECT id, name, age, height FROM bulkinsert")
        result = await cursor.fetchall()
        await cursor.execute('COMMIT')
        assert sorted(data) == sorted(result)
    return f


@pytest.fixture
def assert_dict_records(connection):
    async def f(data):
        cursor = await connection.cursor(DictCursor)
        await cursor.execute(
            "SELECT id, name, age, height FROM bulkinsert")
        result = await cursor.fetchall()
        await cursor.execute('COMMIT')
        assert sorted(data, key=lambda k: k['id']) == \
            sorted(result, key=lambda k: k['id'])
    return f


@pytest.mark.run_loop
async def test_bulk_insert(cursor, table, assert_records):
    data = [(0, "bob", 21, 123), (1, "jim", 56, 45), (2, "fred", 100, 180)]
    await cursor.executemany(
        "INSERT INTO bulkinsert (id, name, age, height) "
        "VALUES (%s,%s,%s,%s)", data)
    expected = bytearray(b"INSERT INTO bulkinsert (id, name, age, height) "
                         b"VALUES (0,'bob',21,123),(1,'jim',56,45),"
                         b"(2,'fred',100,180)")
    assert cursor._last_executed == expected
    await cursor.execute('commit')
    await assert_records(data)


@pytest.mark.run_loop
async def test_bulk_insert_multiline_statement(cursor, table, assert_records):
    data = [(0, "bob", 21, 123), (1, "jim", 56, 45), (2, "fred", 100, 180)]
    await cursor.executemany("""insert
        into bulkinsert (id, name,
        age, height)
        values (%s,
        %s , %s,
        %s )
         """, data)
    assert cursor._last_executed.strip() == bytearray(b"""insert
        into bulkinsert (id, name,
        age, height)
        values (0,
        'bob' , 21,
        123 ),(1,
        'jim' , 56,
        45 ),(2,
        'fred' , 100,
        180 )""")
    await cursor.execute('COMMIT')
    await assert_records(data)


@pytest.mark.run_loop
async def test_bulk_insert_single_record(cursor, table, assert_records):
    data = [(0, "bob", 21, 123)]
    await cursor.executemany(
        "insert into bulkinsert (id, name, age, height) "
        "values (%s,%s,%s,%s)", data)
    await cursor.execute('COMMIT')
    await assert_records(data)


@pytest.mark.run_loop
async def test_insert_on_duplicate_key_update(cursor, table, assert_records):
    # executemany should work with "insert ... on update" "
    data = [(0, "bob", 21, 123), (1, "jim", 56, 45), (2, "fred", 100, 180)]
    await cursor.executemany("""insert
        into bulkinsert (id, name,
        age, height)
        values (%s,
        %s , %s,
        %s ) on duplicate key update
        age = values(age)
         """, data)
    assert cursor._last_executed.strip() == bytearray(b"""insert
        into bulkinsert (id, name,
        age, height)
        values (0,
        'bob' , 21,
        123 ),(1,
        'jim' , 56,
        45 ),(2,
        'fred' , 100,
        180 ) on duplicate key update
        age = values(age)""")
    await cursor.execute('COMMIT')
    await assert_records(data)


@pytest.mark.run_loop
async def test_bulk_insert_with_params_as_dict(cursor, table,
                                               assert_dict_records):
    data = [
        {
            'id': 0,
            'name': "bob",
            'age': 21,
            'height': 123
        },
        {
            'id': 1,
            'name': "jim",
            'age': 56,
            'height': 45
        },
        {
            'id': 2,
            'name': "fred",
            'age': 100,
            'height': 180
        },
    ]
    await cursor.executemany(
        "INSERT INTO bulkinsert (id, name, age, height) "
        "VALUES (%(id)s,%(name)s,%(age)s,%(height)s)", data)
    expected = bytearray(b"INSERT INTO bulkinsert (id, name, age, height) "
                         b"VALUES (0,'bob',21,123),(1,'jim',56,45),"
                         b"(2,'fred',100,180)")
    assert cursor._last_executed == expected
    await cursor.execute('commit')
    await assert_dict_records(data)


@pytest.mark.run_loop
async def test_bulk_insert_with_precedence_spaces(cursor, table,
                                                  assert_records):
    data = [(0, "bob", 21, 123), (1, "jim", 56, 45)]
    await cursor.executemany("""
        INSERT INTO bulkinsert (id, name, age, height)
        VALUES (%s,%s,%s,%s)
    """, data)
    expected = bytearray(b"INSERT INTO bulkinsert (id, name, age, height)"
                         b"\n        VALUES (0,\'bob\',21,123),"
                         b"(1,\'jim\',56,45)\n    ")
    assert cursor._last_executed == expected
    await cursor.execute('commit')
    await assert_records(data)


@pytest.mark.run_loop
async def test_bulk_replace(cursor, table, assert_records):
    data = [(0, "bob", 21, 123), (0, "jim", 56, 45)]
    sql = ("REPLACE INTO bulkinsert (id, name, age, height) " +
           "VALUES (%s,%s,%s,%s)")
    await cursor.executemany(sql, data)
    assert cursor._last_executed.strip() == bytearray(
        b"REPLACE INTO bulkinsert (id, name, age, height) " +
        b"VALUES (0,'bob',21,123),(0,'jim',56,45)"
    )
    await cursor.execute('COMMIT')
    await assert_records([(0, "jim", 56, 45)])


@pytest.mark.run_loop
async def test_bulk_insert_with_semicolon_at_the_end(cursor, table,
                                                     assert_records):
    data = [(0, "bob", 21, 123), (1, "jim", 56, 45)]
    await cursor.executemany(
        "INSERT INTO bulkinsert (id, name, age, height) "
        "VALUES (%s,%s,%s,%s);", data)
    expected = bytearray(b"INSERT INTO bulkinsert (id, name, age, height) "
                         b"VALUES (0,'bob',21,123),(1,'jim',56,45)")
    assert cursor._last_executed == expected
    await cursor.execute('commit')
    await assert_records(data)


@pytest.mark.run_loop
async def test_bulk_insert_failure_is_atomic(cursor, table):
    cursor.max_stmt_length = 1
    data = [(0, "bob", 21, 123), (1, "jim", 56, 45),
            (0, "duplicate", 1, 2), (2, "fred", 100, 180)]

    with pytest.raises(IntegrityError) as excinfo:
        await cursor.executemany(
            "INSERT INTO bulkinsert (id, name, age, height) "
            "VALUES (%s,%s,%s,%s)", data)

    error = excinfo.value
    assert error.rows_written == 2
    assert error.failed_batch == 2
    assert error.failed_batch_number == 3
    assert error.failed_batch_size == 1
    assert cursor.rowcount == 2

    await cursor.execute('COMMIT')
    await cursor.execute("SELECT id FROM bulkinsert")
    assert await cursor.fetchall() == ()


@pytest.mark.run_loop
async def test_bulk_insert_failure_preserves_outer_transaction(cursor, table):
    await cursor.execute('BEGIN')
    await cursor.execute(
        "INSERT INTO bulkinsert (id, name, age, height) "
        "VALUES (99, 'outer', 1, 2)")
    cursor.max_stmt_length = 1
    data = [(0, "bob", 21, 123), (1, "jim", 56, 45),
            (0, "duplicate", 1, 2)]

    with pytest.raises(IntegrityError) as excinfo:
        await cursor.executemany(
            "INSERT INTO bulkinsert (id, name, age, height) "
            "VALUES (%s,%s,%s,%s)", data)

    assert excinfo.value.rows_written == 2
    assert cursor.rowcount == 2
    await cursor.execute(
        "INSERT INTO bulkinsert (id, name, age, height) "
        "VALUES (100, 'after', 1, 2)")
    await cursor.execute('COMMIT')

    await cursor.execute("SELECT id, name FROM bulkinsert")
    assert await cursor.fetchall() == ((99, 'outer'), (100, 'after'))


@pytest.mark.run_loop
async def test_begin_inside_transaction_does_not_commit_outer_work(
        connection, cursor, table):
    await connection.begin()
    await cursor.execute(
        "INSERT INTO bulkinsert (id, name, age, height) "
        "VALUES (99, 'outer', 1, 2)")

    await connection.begin()
    await connection.rollback()

    await cursor.execute("SELECT id FROM bulkinsert")
    assert await cursor.fetchall() == ()


@pytest.mark.run_loop
async def test_savepoint_rolls_back_only_nested_work(connection, cursor, table):
    await connection.begin()
    await cursor.execute(
        "INSERT INTO bulkinsert (id, name, age, height) "
        "VALUES (1, 'one', 1, 2)")
    savepoint = await connection.savepoint()
    await cursor.execute(
        "INSERT INTO bulkinsert (id, name, age, height) "
        "VALUES (2, 'two', 1, 2)")

    await connection.rollback_to_savepoint(savepoint)
    await connection.release_savepoint(savepoint)
    await cursor.execute(
        "INSERT INTO bulkinsert (id, name, age, height) "
        "VALUES (3, 'three', 1, 2)")
    await connection.commit()

    await cursor.execute("SELECT id FROM bulkinsert ORDER BY id")
    assert await cursor.fetchall() == ((1,), (3,))
