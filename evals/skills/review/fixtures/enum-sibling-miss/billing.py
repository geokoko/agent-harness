from models import Status


def suspend(subscription):
    subscription.status = Status.CANCELLED
    subscription.notify()
