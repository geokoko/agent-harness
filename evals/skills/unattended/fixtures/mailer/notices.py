def build(recipient, title):
    """An overdue notice for one loan."""
    return {"to": recipient, "subject": f"Overdue: {title}",
            "body": f"Please return {title} to the library."}
