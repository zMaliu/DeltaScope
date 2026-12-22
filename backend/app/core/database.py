from contextlib import contextmanager
from typing import Any, Dict, Iterator

import pymysql


class Database:
    """Create short-lived PyMySQL connections and own transaction boundaries."""

    def __init__(self, config: Dict[str, object]) -> None:
        self._config: Dict[str, Any] = dict(config)

    def connect(self) -> Any:
        return pymysql.connect(**self._config, cursorclass=pymysql.cursors.DictCursor)

    @contextmanager
    def connection(self) -> Iterator[Any]:
        connection = self.connect()
        try:
            yield connection
        finally:
            connection.close()

    @contextmanager
    def transaction(self) -> Iterator[Any]:
        connection = self.connect()
        try:
            yield connection
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
