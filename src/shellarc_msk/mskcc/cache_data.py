from collections import UserDict

from shellarc_msk.mskex.msk_objerror import MSKObject_CachingError

MSKCC_NULL = object()

class MSKCC_CacheData(UserDict):
    def cache_data(self, callable_obj, index, rtn, source_hash):
        """Store a callable's return value in the cache for a given index and hash.

        Args:
            callable_obj: Callable whose return value is being cached.
            index: Cache lookup key under the callable's entry.
            rtn: Return value to cache.
            source_hash: Hash of the backing binary data; mismatches reset prior entries.

        Raises:
            MSKObject_CachingError: If `callable_obj` is not callable.
        """
        if not callable(callable_obj):
            raise MSKObject_CachingError(
                msg="Cache data must be linked to a callable"
            )
        self.setdefault(callable_obj, {})
        if source_hash != self[callable_obj].get("source_hash", ""):
            self[callable_obj]["source_hash"] = source_hash
            self[callable_obj]["data"] = {}
        self[callable_obj].setdefault("data", {})[index] = rtn

    def find_cache(self, callable_obj, index, source_hash):
        """Look up a cached return value for a callable, index, and source hash.

        Args:
            callable_obj: Callable whose cached entry is queried.
            index: Cache lookup key under the callable's entry.
            source_hash: Expected hash of the backing binary data.

        Returns:
            The cached return value if found and `source_hash` matches, otherwise
            `MSKCC_NULL`.

        Raises:
            MSKObject_CachingError: If `callable_obj` is not callable.
        """
        if not callable(callable_obj):
            raise MSKObject_CachingError(
                msg="Cache data must be linked to a callable"
            )
        if callable_obj not in self:
            return MSKCC_NULL
        if source_hash != self[callable_obj].get("source_hash", ""):
            return MSKCC_NULL
        return self[callable_obj].get("data", {}).get(index, MSKCC_NULL)

    def __setitem__(self, key, value):
        super().__setitem__(key, value)

    def __getitem__(self, key):
        return super().__getitem__(key)

MSKCC_CACHE = MSKCC_CacheData({})

# cache_scheme = {
#     {
#         callable : {
#             source_hash : str,
#             data : {index : rtn}
#         }
#     }
# }