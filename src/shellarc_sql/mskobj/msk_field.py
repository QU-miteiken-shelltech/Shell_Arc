import sqlite3
import re
from typing import (
    Literal, TypedDict, Optional, 
    Self
)

from shellarc_sql.mskobj.msk_db import MSK_Database
from shellarc_sql.mskobj.msk_container import MSK_Container

class Property_Scheme(TypedDict):
    prop_name: str
    sql_type: Literal["INTEGER", "TEXT", "DATETIME"]
    is_unique: bool
    default_val: Optional[str]
    default_iterator: Optional[str]
    literal: Optional[list[str]]


class MSK_Field:
    def __init__(self, field_name: str):
        self.field_name = field_name

    def list_prop(self) -> list[str]:
        cur = MSK_Database.MSK_DATABASE_CONN.cursor()
        cur.execute(
            f"PRAGMA table_info({self.field_name})"
        )
        return [row[1] for row in cur.fetchall()]

    def property_literal(self, prop_name: str) -> Optional[list[str]]:
        if prop_name not in self.list_prop():
            raise ValueError(f"Property {prop_name} not exist")
        
        cur = MSK_Database.MSK_DATABASE_CONN.cursor()
        cur.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name=?",
            (self.field_name,),
        )
        row = cur.fetchone()
        if not row or not row[0]:
            return None

        create_sql = row[0]
        pattern = re.compile(
            r"CHECK\s*\(\s*\"?(\w+)\"?\s+IN\s*\(([^)]+)\)\s*\)",
            re.IGNORECASE,
        )
        for col_name, raw_values in pattern.findall(create_sql):
            if col_name == prop_name:
                literals = re.findall(r"'([^']*)'", raw_values)
                return literals
        return None

    def make_prop(self, prop: Property_Scheme):
        sql_code = (
            f"ALTER TABLE {self.field_name} "
            f"ADD COLUMN {prop["prop_name"]} {prop["sql_type"]} "
        )
        if prop["default_val"] is not None:
            sql_code += f"DEFAULT {prop['default_val']} "
        if prop["literal"] is not None:
            sql_code += f"CHECK ({prop['prop_name']} IN ({", ".join([f"\'{x}\'" for x in prop['literal']])})) "
        
        MSK_Database.MSK_DATABASE_CONN.cursor().execute(sql_code)
        MSK_Database.MSK_DATABASE_CONN.commit()

    def filter_container(self, 
                         conditions: list[tuple[str, str]] #[(prop_name, val)]
                         ) -> list[MSK_Container]:
        _conditions_internal = list(zip(*conditions))
        cur = MSK_Database.MSK_DATABASE_CONN.cursor()
        cur.execute(
            f"SELECT idx FROM {self.field_name} WHERE {
                " AND ".join([f'{prop_name} = ?' for prop_name in _conditions_internal[0]])
            }",
            _conditions_internal[1]
        )
        matched_idx = cur.fetchall()
        return [
            MSK_Container(container_index=idx[0]) for idx in matched_idx
        ]

    @classmethod
    def create_field(cls, 
                     field_name: str, 
                     prop_schemes: list[Property_Scheme]
                     ) -> Self:
        MSK_Database.MSK_DATABASE_CONN.cursor().execute(f"""
            CREATE TABLE IF NOT EXISTS {field_name} (
                idx TEXT PRIMARY KEY
            )
        """)
        MSK_Database.MSK_DATABASE_CONN.commit()

        field_obj = MSK_Field(field_name=field_name)
        for prop_scheme in prop_schemes:
            field_obj.make_prop(prop=prop_scheme)

        return field_obj


# def test1():
#     properties : list[Property_Scheme] = [
#         {
#             "prop_name": "cut_num",
#             "sql_type": "TEXT",
#             "is_unique": False,
#             "default_iterator": None,
#             "default_val": None,
#             "literal": None
#         },
#         {
#             "prop_name": "work",
#             "sql_type": "TEXT",
#             "is_unique": False,
#             "default_iterator": None,
#             "default_val": None,
#             "literal": None
#         },
#         {
#             "prop_name": "artist",
#             "sql_type": "TEXT",
#             "is_unique": False,
#             "default_iterator": None,
#             "default_val": None,
#             "literal": None
#         },
#         {
#             "prop_name": "checker",
#             "sql_type": "TEXT",
#             "is_unique": False,
#             "default_iterator": None,
#             "default_val": None,
#             "literal": None
#         },
#         {
#             "prop_name": "progress",
#             "sql_type": "TEXT",
#             "is_unique": False,
#             "default_iterator": None,
#             "default_val": "未振り分け",
#             "literal": ["未振り分け", "進行中", "確認中", "完成"]
#         }
#     ]
#     MSK_Field.create_field(
#         field_name="ShotWork",
#         prop_schemes=properties
#     )

# def test2():
#     print(MSK_Field(field_name="ShotWork").property_literal(prop_name="cut_num"))


# if __name__  == "__main__":
#     test2()
