"""전체 테스트 공용 설정.

sqlite.py 와 test_sqlite.py 는 import 시점에 SQLITE_DB_LOCATION 을 읽는다.
기본값(/etc/todos/todo.db)은 쓰기 권한이 없는 환경(샌드박스, 일반 사용자)에서
PermissionError 를 일으키므로, 아무 모듈도 import 되기 전에 임시 폴더로 지정한다.
이미 환경변수가 설정되어 있으면(예: CI, 도커) 그 값을 그대로 쓴다.
"""
import os
import tempfile

os.environ.setdefault(
    "SQLITE_DB_LOCATION",
    os.path.join(tempfile.mkdtemp(prefix="todo-test-"), "todo.db"),
)
