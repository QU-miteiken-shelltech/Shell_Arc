from functools import wraps
from typing import Callable, Any
import xxhash
import time
import sys, os

from shellarc_msk.mskcc.cache_data import MSKCC_CACHE, MSKCC_NULL
from shellarc_msk.mskex.msk_objerror import MSKObject_CachingError

MASTER_COUNT = 0

def mskcc_object_cache(source: Callable[[Any], Any] | bytearray):
    """Create a decorator that caches method results in `MSKCC_CACHE`.

    The wrapped method must receive an `allow_make` keyword argument and, when
    `allow_make` is falsy, a non-`None` `*_index` keyword argument (raising
    `MSKObject_CachingError` otherwise). Cache entries are invalidated whenever
    the `xxh3_64` hash of `source` changes.

    Args:
        source: Backing `bytearray` or callable accepting `self` that returns
            binary data (or `None`) used to compute the cache invalidation hash.

    Returns:
        A decorator wrapping a bound method with cache lookup and storage.
    """
    def decorator(func):
        @wraps(func)
        def wrapper(self, *args, **kwargs):
            # if __debug__:
            #     ts = time.time()
            #     global MASTER_COUNT
            #     MASTER_COUNT += 1

            #     chain = []
            #     frame = sys._getframe(1)
                
            #     while frame:
            #         filename = os.path.basename(frame.f_code.co_filename)
            #         lineno = frame.f_lineno
            #         chain.append(f"{filename}:{lineno}")
            #         frame = frame.f_back
            #     called_from = " -> ".join(reversed(chain))

            source_bin = source(self) if callable(source) else source
            source_hash = xxhash.xxh3_64_hexdigest(source_bin) if source_bin is not None else "0" * 16
            index = None
            if not kwargs["allow_make"]:
                for k, v in kwargs.items():
                    if k.endswith("_index"): 
                        index = v
                if index is None:
                    raise MSKObject_CachingError(
                        msg="None index is passed for caching which is invalid"
                    )
                cached = MSKCC_CACHE.find_cache(
                    callable_obj=func,
                    index=index,
                    source_hash=source_hash
                )
                if cached is not MSKCC_NULL:
                    return cached
            data = func(self, *args, **kwargs)
            MSKCC_CACHE.cache_data(
                callable_obj=func,
                index=index,
                rtn=data,
                source_hash=source_hash
            )
            return data
        return wrapper
    return decorator