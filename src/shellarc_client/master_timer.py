import time

starting_time = 0

def start_timer(clear: bool=False):
    """Start or reset the module-level reference timer.

    Updates ``starting_time`` to the current epoch time, unless ``clear`` is
    False and ``starting_time`` is ``0``.

    Args:
        clear: Whether to set or reset ``starting_time`` even when it is ``0``.
    """
    global starting_time
    if not clear and starting_time == 0:
        return
    starting_time = time.time()

def capture_timer(text: str=""):
    """Print the elapsed time in seconds since ``starting_time``.

    Args:
        text: Optional label printed before the elapsed duration.
    """
    global starting_time
    time_elasped = time.time() - starting_time
    print(f"{text} - {time_elasped}s")
