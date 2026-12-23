import sqlite3
import atexit

DBPATH = "/Users/shiinaayame/Documents/ShellArc2027/sample.sqlite"

class MSKDB_Meta(type):
    _dbconn : sqlite3.Connection | None = None
    _atexit_registered : bool = False

    @property
    def MSK_DATABASE_CONN(cls) -> sqlite3.Connection:
        if cls._dbconn is None:
            cls._dbconn = sqlite3.connect(DBPATH)
            if not cls._atexit_registered:
                atexit.register(cls._close_db)
                cls._atexit_registered = True
        return cls._dbconn

    def _close_db(cls): 
        if cls._dbconn is not None:
            cls._dbconn.close()
            cls._dbconn = None

class MSK_Database(metaclass=MSKDB_Meta):
    pass