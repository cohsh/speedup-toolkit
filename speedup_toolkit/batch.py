"""Run trusted comparisons on independent resources."""

from collections import defaultdict, deque
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
import inspect

from .analysis import _count, _name


def _plan(tasks):
    plan = []
    seen = set()
    for task in tasks:
        if not isinstance(task, (tuple, list)) or len(task) != 3:
            raise ValueError("Expected each task to contain a name, lane and callback")
        name, lane, callback = task
        if _name(name) in seen:
            raise ValueError("Task names must be unique")
        seen.add(name)
        try:
            inspect.signature(callback).bind()
        except (TypeError, ValueError) as exc:
            raise ValueError("Supply an inspectable callback accepting zero arguments") from exc
        for target in (callback, callback.__call__):
            if (inspect.iscoroutinefunction(target) or inspect.isasyncgenfunction(target)
                    or inspect.isgeneratorfunction(target)):
                raise ValueError("Use synchronous callbacks that finish their work before returning")
        plan.append((name, _name(lane), callback))
    if not plan:
        raise ValueError("Supply at least one task")
    return plan


def _execute(name, lane, callback):
    try:
        return dict(name=name, lane=lane, status="completed", result=callback())
    except Exception as exc:
        return dict(name=name, lane=lane, status="failed", error_type=type(exc).__name__)


def _parallel(plan, workers):
    queues = defaultdict(deque)
    for index, (_, lane, _) in enumerate(plan):
        queues[lane].append(index)
    ready = deque(queues.values())
    active = {}
    results = [None] * len(plan)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        while ready or active:
            while ready and len(active) < workers:
                queue = ready.popleft()
                index = queue.popleft()
                active[pool.submit(_execute, *plan[index])] = index, queue
            finished, _ = wait(active, return_when=FIRST_COMPLETED)
            for future in finished:
                index, queue = active.pop(future)
                results[index] = future.result()
                if queue:
                    # Give other ready lanes a turn before reusing this one.
                    ready.append(queue)
    return results


def batch(*, tasks, workers=1):
    """Run each lane in order and return one execution record per task in input order."""
    _count(workers)
    plan = _plan(tasks)
    results = [_execute(*task) for task in plan] if workers == 1 else _parallel(plan, workers)
    failed = sum(row["status"] == "failed" for row in results)
    return dict(counts=dict(completed=len(results) - failed, failed=failed), results=results)
