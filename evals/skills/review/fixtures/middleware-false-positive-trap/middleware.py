from routes import routes


def dispatch(path, user):
    if path.startswith('/admin/') and not (user and user.is_admin):
        return 403, 'Forbidden'
    return 200, routes[path]()
