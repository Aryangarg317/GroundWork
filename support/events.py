import queue
import threading

listeners = set()
lock = threading.Lock()


def publish(event, data, customer_id=None, agent_only=False):
    payload = {'event': event, 'data': data, 'customer_id': customer_id, 'agent_only': agent_only}
    with lock:
        targets = list(listeners)
    for user, channel in targets:
        if agent_only and user.role not in ('agent', 'admin'):
            continue
        if customer_id and user.role == 'customer' and user.id != customer_id:
            continue
        try:
            channel.put_nowait(payload)
        except queue.Full:
            try:
                channel.get_nowait()
                channel.put_nowait(payload)
            except queue.Empty:
                pass
