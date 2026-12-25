# Chapter 63 Celery lab: queue one task, wait for it.
import celery_lab

result = celery_lab.send_reminder.delay(7)
print("result:", result.get(timeout=60))
