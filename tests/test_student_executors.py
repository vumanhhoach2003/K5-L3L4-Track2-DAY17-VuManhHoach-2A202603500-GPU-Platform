"""Checks for ordering and concurrency in the student executors."""
import asyncio
import unittest

from lab.s2.executors import run_async, run_processes


class ProcessTests(unittest.TestCase):
    def test_spawn_preserves_task_order(self):
        self.assertEqual(run_processes(pow, [(2, 3), (3, 2), (5, 2)], 2), [8, 9, 25])


class AsyncTests(unittest.IsolatedAsyncioTestCase):
    async def test_out_of_order_completion_respects_limit_and_result_order(self):
        active = peak = 0

        async def task(i):
            nonlocal active, peak
            active += 1
            peak = max(peak, active)
            try:
                await asyncio.sleep((5 - i) * 0.01)
                return i
            finally:
                active -= 1

        result = await run_async(task, [(i,) for i in range(5)], 2)
        self.assertEqual(result, list(range(5)))
        self.assertEqual(peak, 2)
        self.assertEqual(active, 0)

    async def test_empty_tasks(self):
        async def task(i):
            return i

        self.assertEqual(await run_async(task, [], 2), [])


if __name__ == "__main__":
    unittest.main()
