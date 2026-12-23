import sqlite3
from typing import Self

from shellarc_sql.mskobj.msk_db import MSK_Database
from shellarc_sql.mskobj.msk_index import MSK_Index

class MSK_Container:
    def __init__(self, container_index: MSK_Index):
        self.container_index = container_index

    def container(self) -> dict | None:
        MSK_Database.MSK_DATABASE_CONN.row_factory = sqlite3.Row
        cur = MSK_Database.MSK_DATABASE_CONN.cursor()
        cur.execute(
            f"SELECT * FROM items WHERE idx = ?",
            (self.container_index, )
        )
        matched_row = cur.fetchone()
        container_dict = dict(matched_row) if matched_row is not None else None
        return container_dict

    @classmethod
    def filter_container(self, 
                         conditions: list[tuple[str, str]] #[(prop_name, val)]
                         ) -> Self:
        conditions_internal = list(zip(*conditions))
        cur = MSK_Database.MSK_DATABASE_CONN.cursor()
        cur.execute(
            f"SELECT idx FROM items WHERE {
                " AND ".join([f'{prop_name} = ?' for prop_name in conditions_internal[0]])
            }",
            conditions_internal[1]
        )
        matched_idx = cur.fetchall()
        return [
            MSK_Container(container_index=idx[0]) for idx in matched_idx
        ]