import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

import aio_pika
from aio_pika.abc import (
    AbstractChannel,
    AbstractConnection,
    AbstractExchange,
    AbstractIncomingMessage,
    AbstractQueue,
)

from app.core.config import get_settings

EXCHANGE_NAME = "pulseflow.events"
DEAD_LETTER_EXCHANGE = "pulseflow.dead-letter"


class Broker:
    def __init__(self, connection: AbstractConnection, channel: AbstractChannel, exchange: AbstractExchange) -> None:
        self.connection = connection
        self.channel = channel
        self.exchange = exchange

    @classmethod
    async def connect(cls) -> "Broker":
        connection = await aio_pika.connect_robust(get_settings().rabbitmq_url)
        channel = await connection.channel(publisher_confirms=True)
        exchange = await channel.declare_exchange(EXCHANGE_NAME, aio_pika.ExchangeType.TOPIC, durable=True)
        await channel.declare_exchange(DEAD_LETTER_EXCHANGE, aio_pika.ExchangeType.TOPIC, durable=True)
        return cls(connection, channel, exchange)

    async def publish(self, event_type: str, payload: dict[str, Any], message_id: str) -> None:
        message = aio_pika.Message(
            body=json.dumps(payload).encode("utf-8"),
            content_type="application/json",
            delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
            message_id=message_id,
            type=event_type,
        )
        await self.exchange.publish(message, routing_key=event_type)

    async def declare_consumer_queue(self, name: str, routing_keys: list[str]) -> AbstractQueue:
        queue = await self.channel.declare_queue(
            name,
            durable=True,
            arguments={"x-dead-letter-exchange": DEAD_LETTER_EXCHANGE},
        )
        for routing_key in routing_keys:
            await queue.bind(self.exchange, routing_key=routing_key)
        return queue

    async def close(self) -> None:
        await self.connection.close()


@asynccontextmanager
async def broker_connection() -> AsyncIterator[Broker]:
    broker = await Broker.connect()
    try:
        yield broker
    finally:
        await broker.close()


async def acknowledge(message: AbstractIncomingMessage) -> None:
    await message.ack()
