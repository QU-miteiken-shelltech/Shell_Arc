import hashlib
import uuid

from shellarc_msk.mskex.msk_objerror import MSKObject_FormatError

class MSK_HexIndex(str):
    def __new__(cls, 
                value: str | None=None, 
                do_make: bool=False):
        if do_make:
            if value is not None:
                value = f"0x{hashlib.md5(value.encode('utf-8')).hexdigest()}"
            else:
                value = f"0x{uuid.uuid4().hex}"

        if value is None:
            return super().__new__(cls, "0x00000000000000000000000000000000")
        
        if not isinstance(value, str):
            raise MSKObject_FormatError(
                msg="MSK_HexIndex must be a Python str based object"
            )
        
        if not value.startswith("0x"):
            raise MSKObject_FormatError(
                msg="MSK_HexIndex must start with '0x'"
            )
        
        hex_part = value[2:]
        if len(hex_part) != 32:
            raise MSKObject_FormatError(
                msg="MSK_HexIndex must be a hexadecimal representation of a 128-bit binary"
            )
        
        try:
            num = int(value, 16)
        except MSKObject_FormatError:
            raise MSKObject_FormatError(msg="Invalid hexadecimal value")
        
        if not (0 <= num < 2**128):
            raise MSKObject_FormatError(msg="Value exceeding")
        
        return super().__new__(cls, value)

    def __str__(self):
        return self

    def to_bytes(self):
        """Convert this hexadecimal index into its 16-byte binary representation.

        Returns:
            16-byte `bytes` representation decoded from the hex digits after `'0x'`.
        """
        bytes_rep = bytes.fromhex(self[2:])
        return bytes_rep

    @classmethod
    def from_bytes(cls, raw: bytes):
        """Construct an `MSK_HexIndex` from a 16-byte raw binary value.

        Args:
            raw: Exactly 16 raw bytes representing a 128-bit index.

        Returns:
            A new `MSK_HexIndex` formatted as `'0x'` followed by 32 hex digits.

        Raises:
            MSKObject_FormatError: If `len(raw) != 16`.
        """
        if len(raw) != 16:
            raise MSKObject_FormatError(
                msg="MSK_HexIndex.from_bytes needs exactly 16 bytes"
            )
        return cls(value=f"0x{raw.hex()}")