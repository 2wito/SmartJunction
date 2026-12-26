from collections.abc import Callable
from contextlib import AbstractContextManager
from datetime import datetime

# Calling it opens a transaction for the duration of a `with` block.
TransactionFactory = Callable[[], AbstractContextManager[None]]

# Returns the current time, including a timezone.
Clock = Callable[[], datetime]

# Delivers a domain event to whoever subscribed to it.
EventPublisher = Callable[[object], None]
