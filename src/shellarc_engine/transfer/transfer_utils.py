import socket

class TransferUtils:
    @staticmethod
    def check_url_connection() -> bool:
        """Check basic internet reachability by opening a socket to ``1.1.1.1:53``.

        Returns:
            ``True`` if the connection succeeds, ``False`` on any exception.
        """
        try:
            socket.create_connection(("1.1.1.1", 53))
            return True
        except Exception as e:
            return False


