from __future__ import annotations

from dataclasses import dataclass
from fnmatch import fnmatch
from typing import Callable
from uuid import uuid4

from .models import Message


SubscriberHandler = Callable[[Message, "MessageBus"], None]


@dataclass(slots=True)
class Subscriber:
    owner_id: str
    pattern: str
    handler: SubscriberHandler


class MessageBus:
    """In-memory pub/sub bus used to decouple agent coordination."""

    def __init__(self) -> None:
        self._subscribers: list[Subscriber] = []
        self._history: list[Message] = []

    def subscribe(self, owner_id: str, pattern: str, handler: SubscriberHandler) -> None:
        self._subscribers.append(Subscriber(owner_id=owner_id, pattern=pattern, handler=handler))

    def publish(self, message: Message) -> Message:
        self._history.append(message)
        for subscriber in self._subscribers:
            if not fnmatch(message.topic, subscriber.pattern):
                continue
            if message.recipients and subscriber.owner_id not in message.recipients:
                continue
            subscriber.handler(message, self)
        return message

    def emit(
        self,
        topic: str,
        sender: str,
        payload: dict,
        *,
        recipients: list[str] | None = None,
        correlation_id: str | None = None,
    ) -> Message:
        message = Message(
            message_id=str(uuid4()),
            topic=topic,
            sender=sender,
            payload=payload,
            recipients=recipients,
            correlation_id=correlation_id,
        )
        return self.publish(message)

    def history(self, topic: str | None = None) -> list[Message]:
        if topic is None:
            return list(self._history)
        return [message for message in self._history if fnmatch(message.topic, topic)]
