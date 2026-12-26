import asyncio

import pytest

from smart_junctions.shared.change_notifier import ChangeNotifier


def test_change_from_another_thread_wakes_every_subscriber():
    async def scenario():
        notifier = ChangeNotifier()
        with notifier.subscribe() as first, notifier.subscribe() as second:
            await asyncio.to_thread(notifier.notify)
            async with asyncio.timeout(2):
                await first.wait()
                await second.wait()

    asyncio.run(scenario())


def test_unsubscribed_listener_is_not_woken():
    async def scenario():
        notifier = ChangeNotifier()
        with pytest.raises(RuntimeError), notifier.subscribe() as changed:
            raise RuntimeError("client disconnected")
        notifier.notify()
        await asyncio.sleep(0)
        assert not changed.is_set()

    asyncio.run(scenario())


def test_notify_without_subscribers_does_nothing():
    ChangeNotifier().notify()


def test_notify_ignores_a_subscriber_whose_event_loop_is_closed():
    notifier = ChangeNotifier()

    async def subscribe():
        return notifier.subscribe().__enter__()

    asyncio.run(subscribe())

    notifier.notify()
