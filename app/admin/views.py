from sqladmin import ModelView

from app.models.tables import Links, OauthAccounts, Users


class UserAdmin(ModelView, model=Users):
    name = "User"
    name_plural = "Users"
    icon = "fa-solid fa-user"

    column_list = [
        Users.id,
        Users.login,
        Users.username,
    ]

    column_details_list = column_list

    column_searchable_list = [
        Users.login,
        Users.username,
    ]

    column_sortable_list = [Users.id]

    can_create = False
    can_edit = False
    can_delete = False
    can_export = False


class LinkAdmin(ModelView, model=Links):
    name = "Link"
    name_plural = "Links"
    icon = "fa-solid fa-link"

    column_list = [
        Links.id,
        Links.uid,
        Links.url,
        Links.hash,
    ]

    column_details_list = column_list

    column_searchable_list = [
        Links.url,
        Links.hash,
    ]

    column_sortable_list = [Links.id]

    can_create = False
    can_edit = False
    can_delete = False
    can_export = False
    
class OauthAccountAdmin(ModelView, model=OauthAccounts):
    name = "Oauth Account"
    name_plural = "Oauth Accounts"
    icon = "fa-solid fa-shield-alt"

    column_list = [
        OauthAccounts.id,
        OauthAccounts.uid,
        OauthAccounts.provider,
        OauthAccounts.provider_user_id,
    ]

    column_details_list = column_list

    column_searchable_list = [
        OauthAccounts.uid,
        OauthAccounts.provider,
        OauthAccounts.provider_user_id,
    ]

    column_sortable_list = [OauthAccounts.id]

    can_create = False
    can_edit = False
    can_delete = False
    can_export = False