import mmap
from typing import Literal, Optional, Callable

from shellarc_msk.mskex.msk_differror import (
    MSKDiff_NonComparableError, MSKDiff_SettingsContradictionError,
    MSKDiff_InsufficientConfigError
)
from shellarc_msk.mskex.msk_objerror import MSKObject_FormatError

class MSKDF_DiffSolver:
    def __init__(self, 
                 ours: bytearray | mmap.mmap, 
                 theirs: bytearray,
                 previous_checked: int,
                 chunk_size: Optional[int]=None):
        self.ours = ours
        self.theirs = theirs
        self.previous_checked = previous_checked
        self.chunk_size = chunk_size

    def identity_diff(self) -> bool:
        """Check whether `ours` and `theirs` are byte-for-byte identical.

        Returns:
            `True` if `self.ours` equals `self.theirs`, otherwise `False`.
        """
        return self.ours == self.theirs

    def parallel_diff(
            self,
            ignore_exceeding: Optional[Literal["ours", "theirs", "both"]] = None
            ) -> list[tuple[bytes, bytes]]:
        """Find differing fixed-size chunks up to `previous_checked`.

        Args:
            ignore_exceeding: Policy specifying which side is permitted to exceed
                `self.previous_checked` (`"ours"`, `"theirs"`, `"both"`, or `None`).

        Returns:
            List of `(ours_chunk, theirs_chunk)` byte pairs for chunks within
            `self.previous_checked` that differ.

        Raises:
            MSKDiff_NonComparableError: If `self.chunk_size` is `None`.
            MSKDiff_SettingsContradictionError: If either buffer is shorter than
                `self.previous_checked`, or if lengths differ and `ignore_exceeding`
                forbids the exceeding side.
            MSKObject_FormatError: If either buffer length is not a multiple of
                `self.chunk_size`.
        """
        if self.chunk_size is None:
            raise MSKDiff_NonComparableError(
                msg="identical chunk size is required for parallel diff"
            )
        
        our_len = len(self.ours)
        their_len = len(self.theirs)
        if our_len < self.previous_checked or their_len < self.previous_checked:
            raise MSKDiff_SettingsContradictionError(
                msg="Current binary file length must not be smaller than the previous checked offset"
            )
        if our_len % self.chunk_size != 0 or their_len % self.chunk_size != 0:
            raise MSKObject_FormatError("Binary data length invalid")
        if our_len != their_len:
            if ((our_len > self.previous_checked and ignore_exceeding == "theirs") or
                (their_len > self.previous_checked and ignore_exceeding == "ours")):
                raise MSKDiff_SettingsContradictionError(msg="Ignoring policy offended")

        iterable_len = self.previous_checked
        mv_ours = memoryview(self.ours)[: iterable_len]
        mv_theirs = memoryview(self.theirs)[: iterable_len]
        diffs = []

        def search(start: int, end: int):
            if iterable_len == 0:
                return []
            if mv_ours[start:end] == mv_theirs[start:end]:
                return

            if end - start == self.chunk_size:
                diffs.append((bytes(mv_ours[start:end]), bytes(mv_theirs[start:end])))
                return

            mid = (((start + end) // 2) // self.chunk_size) * self.chunk_size
            if mid == start:
                mid = start + self.chunk_size
            elif mid == end:
                mid = end - self.chunk_size

            search(start, mid)
            search(mid, end)
        search(0, iterable_len)

        return diffs

    def excessive_diff(
            self,
            exceeding: Literal["ours", "theirs", "both"]="ours",
            conflict_solver: Optional[Callable]=None
            ) -> dict[Literal["ours", "theirs"], list[bytes]] | bytearray:
        """Extract or resolve data appended past `previous_checked`.

        Args:
            exceeding: Which side may have bytes beyond `self.previous_checked`
                (`"ours"`, `"theirs"`, or `"both"`). Defaults to `"ours"`.
            conflict_solver: Callable taking `{"ours": list[bytes], "theirs": list[bytes]}`
                to resolve chunks when both sides exceed `self.previous_checked`
                and `self.chunk_size` is set.

        Returns:
            A chunk dictionary `{"ours": ..., "theirs": ...}` (or `conflict_solver`
            result) when `self.chunk_size` is set or neither side exceeds
            `self.previous_checked`; otherwise a `bytearray` slice (or concatenated
            excess slices when both sides exceed) when `self.chunk_size` is `None`.

        Raises:
            MSKDiff_InsufficientConfigError: If `exceeding == "both"` and
                `conflict_solver` is `None`.
            MSKDiff_SettingsContradictionError: If either buffer is shorter than
                `self.previous_checked`, if an unexpected side exceeds
                `self.previous_checked`, or if `self.chunk_size` is set and either
                buffer length is not a multiple of `self.chunk_size`.
        """
        if exceeding == "both" and conflict_solver is None:
            raise MSKDiff_InsufficientConfigError(
                msg="A callable conflict solver method is needed to solver multiple exceeding pairs"
            )
        
        our_len = len(self.ours)
        their_len = len(self.theirs)
        if our_len < self.previous_checked or their_len < self.previous_checked:
            raise MSKDiff_SettingsContradictionError(
                msg="Current binary file length must not be smaller than the previous checked offset"
            )
        if our_len - self.previous_checked  == their_len - self.previous_checked == 0:
            return { "ours": [], "theirs": [] }
        
        if ((our_len > self.previous_checked and exceeding == "theirs") or
            (their_len > self.previous_checked and exceeding == "ours")):
            raise MSKDiff_SettingsContradictionError(
                msg="Exceeding target mismatch"
            )
        if (self.chunk_size is not None and
            (our_len % self.chunk_size != 0 or their_len % self.chunk_size != 0)):
            raise MSKDiff_SettingsContradictionError(
                msg="Binary data length not eqial while chunk size is fixed"
            )
        
        exceeding_start = self.previous_checked
        if (exceeding != "both" or 
            our_len == self.previous_checked or their_len == self.previous_checked):
            if exceeding == "both":
                exceeding = "ours" if their_len == self.previous_checked else "theirs"
            ba = self.ours[exceeding_start :] if exceeding == "ours" else self.theirs[exceeding_start :]
            if self.chunk_size is None:
                return ba
            rtn = { "ours": [], "theirs": [] }
            rtn[exceeding] = [bytes(ba[i : i + self.chunk_size]) for i in range(0, len(ba), self.chunk_size)] 
            return rtn
        else:
            if self.chunk_size is None:
                return self.ours[exceeding_start :] + self.theirs[exceeding_start :]
            ours_ba = self.ours[exceeding_start :]
            theirs_ba = self.theirs[exceeding_start :]
            bytes_dict : dict[Literal["ours", "theirs"], list[bytes]] = {
                "ours": [
                    bytes(ours_ba[i : i + self.chunk_size]) 
                    for i in range(0, len(ours_ba), self.chunk_size)
                ],
                "theirs": [
                    bytes(theirs_ba[i : i + self.chunk_size]) 
                    for i in range(0, len(theirs_ba), self.chunk_size)
                ]
            }
            return conflict_solver(bytes_dict)
        
        