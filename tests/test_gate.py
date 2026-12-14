import asyncio
import gc
import unittest
from collections import Counter
from types import SimpleNamespace

from services.gate import RequestGate


class GateTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.gate = RequestGate()
        self.config = SimpleNamespace(admin_id=0, daily_limit=2, global_daily_limit=5)
        self.counts = Counter()

    async def get_usage(self, uid, day):
        return self.counts[uid], sum(self.counts.values())

    async def increment_usage(self, uid, day):
        await asyncio.sleep(0)
        self.counts[uid] += 1

    def request(self, uid):
        return self.gate.reserve(self, uid, 1, self.config)

    async def test_global_limit(self):
        results = await asyncio.gather(*(self.request(i) for i in range(1, 51)))
        self.assertEqual(results.count(None), 5)
        self.assertEqual(sum(self.counts.values()), 5)
        self.assertIsNone(await self.request(0))

    async def test_personal_limit(self):
        results = await asyncio.gather(*(self.request(1) for _ in range(3)))
        self.assertEqual(results.count(None), 2)
        self.assertEqual(self.counts[1], 2)

    async def test_reset_waits(self):
        history = []

        async def reset():
            async with self.gate.dialogue(1):
                history.clear()

        async with self.gate.dialogue(1):
            task = asyncio.create_task(reset())
            await asyncio.sleep(0)
            self.assertFalse(task.done())
            self.assertFalse(self.gate.dialogue(2).locked())
            history.append('answer')
        await asyncio.wait_for(task, 1)
        self.assertEqual(history, [])

    async def test_inactive_locks_released(self):
        for uid in range(100):
            async with self.gate.dialogue(uid):
                pass
        gc.collect()
        self.assertEqual(len(self.gate._users), 0)
