"""Run trusted comparisons on independent resources."""

from collections import defaultdict, deque
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from contextlib import nullcontext
import inspect
from pathlib import Path

from .analysis import _count, _name
from .storage import _checkpoint, _fingerprint, _locked, _read, _write


def _synchronous(callback, *args):
    try:
        inspect.signature(callback).bind(*args)
    except (TypeError, ValueError) as exc:
        raise ValueError("Supply an inspectable callback with the expected arguments") from exc
    for target in (callback, callback.__call__):
        if (inspect.iscoroutinefunction(target) or inspect.isasyncgenfunction(target)
                or inspect.isgeneratorfunction(target)):
            raise ValueError("Use synchronous callbacks that finish their work before returning")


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
        _synchronous(callback)
        plan.append((name, _name(lane), callback))
    if not plan:
        raise ValueError("Supply at least one task")
    return plan


def _execute(name, lane, callback, save):
    try:
        row = dict(name=name, lane=lane, status="completed", result=callback())
    except Exception as exc:
        row = dict(name=name, lane=lane, status="failed", error_type=type(exc).__name__)
    # A storage error must stop the caller, not become a task exception.
    if save is not None:
        save(row)
    return row


def _parallel(plan, workers, save):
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
                active[pool.submit(_execute, *plan[index], save)] = index, queue
            finished, _ = wait(active, return_when=FIRST_COMPLETED)
            for future in finished:
                index, queue = active.pop(future)
                results[index] = future.result()
                if queue:
                    # Give other ready lanes a turn before reusing this one.
                    ready.append(queue)
    return results


def _receipts(root, plan, workers, context, resume, verify):
    # Task names are opaque labels. Each slot has one writer and one atomic
    # replacement, even if an earlier task on another lane is still running.
    labels = [(name, lane) for name, lane, _ in plan]
    _, state = _checkpoint(root, "batch", context, [workers, labels], resume=resume)
    paths = {name: root / f"task-{i}.json" for i, (name, _) in enumerate(labels)}

    def save(row):
        _write(paths[row["name"]], dict(key=state["key"], row=row))

    saved = {}
    for name, lane in labels:
        path = paths[name]
        if path.is_symlink():
            raise ValueError("Expected an ordinary task receipt")
        if not path.exists():
            continue
        data = _read(path)
        row = data["row"]
        if data["key"] != state["key"] or row["name"] != name or row["lane"] != lane:
            raise ValueError("Mismatched batch task")
        if row["status"] == "completed":
            before = _fingerprint(row)
            if verify(name, row["result"]) is not True or before != _fingerprint(row):
                raise ValueError("Stored task evidence did not reproduce")
        elif row["status"] != "failed":
            raise ValueError("Invalid execution status")
        saved[name] = row
    return saved, save


def batch(*, tasks, workers=1, checkpoint=None, context=None, resume=False, verify=None):
    """Run independent lanes and optionally resume verified, whole-task results."""
    _count(workers)
    plan = _plan(tasks)
    if type(resume) is not bool:
        raise ValueError("Expected a boolean for resume")
    if checkpoint is None and (context is not None or resume):
        raise ValueError("Supply a checkpoint directory")
    if resume:
        _synchronous(verify, "task", None)
    elif verify is not None:
        raise ValueError("Verification applies only to resumed batches")
    root = None if checkpoint is None else Path(checkpoint).absolute()
    with _locked(root) if root is not None else nullcontext():
        saved, save = {}, None
        if root is not None:
            saved, save = _receipts(root, plan, workers, context, resume, verify)
        pending = [task for task in plan if task[0] not in saved]
        fresh = ([_execute(*task, save) for task in pending] if workers == 1
                 else _parallel(pending, workers, save))
        rows = {**saved, **{row["name"]: row for row in fresh}}
        results = [rows[name] for name, _, _ in plan]
    failed = sum(row["status"] == "failed" for row in results)
    report = dict(counts=dict(completed=len(results) - failed, failed=failed), results=results)
    if root is not None:
        report["reused"] = list(saved)
    return report
