# Chapter 63 Celery lab (optional): a task queue beside the
# database worker, with Redis as the broker. Otahque's own
# reminders use the database worker (Chapter 44); this lab only
# shows the same idea with a second tool.
from celery import Celery

app = Celery(
    "labs",
    broker="redis://redis:6379/1",
    backend="redis://redis:6379/2",
)


@app.task
def send_reminder(event_id: int) -> str:
    return f"reminder queued for event {event_id}"
