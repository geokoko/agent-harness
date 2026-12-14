from models import Status


class Subscription:
    status = Status.ACTIVE

    def notify(self):
        message = {
            Status.ACTIVE: "Your subscription is active.",
            Status.CANCELLED: "Your subscription has ended.",
        }[self.status]
        return message
