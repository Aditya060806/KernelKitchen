"""Compare queue policies with a deterministic five-worker workload.

Round robin uses virtual time and resumable work slices. The live order simulator
runs each order through completion once started.
"""
from collections import deque
from heapq import heappop, heappush
from statistics import mean

from order_queue import Order, OrderQueue


def run(policy):
    # One burst of Normal orders, followed by sustained VIP arrivals.
    orders = [Order(3, str(i), "bench", created_at=0) for i in range(25)]
    orders += [Order(1, str(25 + i), "bench", created_at=(i + 1) * .1) for i in range(300)]
    pending = deque(orders)
    ready = deque()
    queue = OrderQueue(policy) if policy != "round_robin" else None
    remaining = {o.order_id: 1.0 for o in orders}
    first_start, finished = {}, {}
    events = []
    now = 0.0
    while len(finished) < len(orders):
        while pending and pending[0].created_at <= now:
            order = pending.popleft()
            if queue is None:
                ready.append(order)
            else:
                queue.enqueue(order)
        while events and events[0][0] <= now:
            _, _, order = heappop(events)
            if remaining[order.order_id] == 0:
                finished[order.order_id] = now
            else:
                ready.append(order)
        while len(events) < 5 and (ready or (queue and queue.queue_length())):
            order = ready.popleft() if queue is None else queue.dequeue(timeout=0)
            first_start.setdefault(order.order_id, now)
            duration = min(.25, remaining[order.order_id]) if queue is None else remaining[order.order_id]
            remaining[order.order_id] -= duration
            heappush(events, (now + duration, order.order_id, order))
        next_events = ([events[0][0]] if events else []) + ([pending[0].created_at] if pending else [])
        if next_events:
            now = min(next_events)
    waits = [first_start[o.order_id] - o.created_at for o in orders if o.priority == 3]
    turnaround = mean(finished[o.order_id] - o.created_at for o in orders)
    print(f"{policy:12} normal wait avg {mean(waits):.2f}s max {max(waits):.2f}s, "
          f"overall turnaround {turnaround:.2f}s, throughput {len(orders) / now:.2f} orders/s")
    return max(waits)


if __name__ == "__main__":
    results = {p: run(p) for p in ("priority", "aging", "fcfs", "round_robin")}
    assert results["aging"] < results["priority"]
