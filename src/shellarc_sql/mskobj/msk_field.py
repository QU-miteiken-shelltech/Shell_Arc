import sqlite3
from typing import (
    Literal, TypedDict, Optional, 
    Self
)

from shellarc_sql.mskobj.msk_db import MSK_Database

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

    def make_prop(self, prop: Property_Scheme):
        sql_code = (
            f"ALTER TABLE {self.field_name} "
            f"ADD COLUMN {prop.prop_name} {prop.sql_type} "
        )
        if prop.default_val is not None:
            sql_code += f"DEFAULT {prop.default_val} "
        if prop.literal is not None:
            sql_code += f"CHECK (status IN ({", ".join([f"\'{x}\'" for x in prop.literal])})) "
        
        MSK_Database.MSK_DATABASE_CONN.cursor().execute(sql_code)
        MSK_Database.MSK_DATABASE_CONN.commit()

    @classmethod
    def create_field(cls, 
                     field_name: str, 
                     prop_schemes: list[Property_Scheme]
                     ) -> Self:
        MSK_Database.MSK_DATABASE_CONN.cursor().execute(f"""
            CREATE TABLE IF NOT EXISTS {field_name}
                idx TEXT PRIMARY KEY,
        """)
        MSK_Database.MSK_DATABASE_CONN.commit()

        field_obj = MSK_Field(field_name=field_name)
        for prop_scheme in prop_schemes:
            field_obj.make_prop(prop=prop_scheme)

        return field_obj
            

