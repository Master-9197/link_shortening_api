from sqladmin import Admin

from app.admin.views import LinkAdmin, OauthAccountAdmin, UserAdmin


def setup_admin(app, engine, auth_backend):
    admin = Admin(
        app=app,
        engine=engine,
        title="Link Shortening Admin",
        authentication_backend=auth_backend,
    )

    admin.add_view(UserAdmin)
    admin.add_view(LinkAdmin)
    admin.add_view(OauthAccountAdmin)
