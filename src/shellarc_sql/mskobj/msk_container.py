import sqlite3
from typing import Self

from shellarc_sql.mskobj.msk_db import MSK_Database
from shellarc_sql.mskobj.msk_index import MSK_Index

class MSK_Container:
    def __init__(self, 
                 field_name: str, 
                 container_index: MSK_Index):
        self.field_name = field_name
        self.container_index = container_index

    def container(self) -> dict | None:
        MSK_Database.MSK_DATABASE_CONN.row_factory = sqlite3.Row
        cur = MSK_Database.MSK_DATABASE_CONN.cursor()
        cur.execute(
            f"SELECT * FROM {self.field_name} WHERE idx = ?",
            (self.container_index, )
        )
        matched_row = cur.fetchone()
        container_dict = dict(matched_row) if matched_row is not None else None
        return container_dict
