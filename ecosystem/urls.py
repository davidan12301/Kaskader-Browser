from django.urls import path

from . import views, community, integrations, chat_media, security, sync, communication, catalog

urlpatterns = [
    path("members/<str:username>/", community.member),
    path("discussion/<int:pk>/", community.discussion),
    path("shorts/<int:pk>/publication/", community.publication),
    path("mail/<int:pk>/external/", integrations.external_mail),
    path("chat/signal/", chat_media.signal),
    path("chat/media/<int:pk>/", views.chat_attachment),
    path("id/password/", security.password_update),
    path("market/<int:pk>/edit/", catalog.edit),
    path("shorts/<int:pk>/video/", catalog.stream),
    path("apps/<slug:app>/<int:pk>/change/", catalog.change),
    path("chat/groups/", communication.create_room),
    path("messages/<slug:app>/<int:pk>/read/", views.mark_read),
    path("mail/<int:pk>/send/", communication.deliver),
    path("drive/upload/", communication.upload),
    path("drive/<int:pk>/", communication.download),
    path("drive/<int:pk>/delete/", communication.remove_file),
    path("sync/code/", sync.issue),
    path("sync/merge/", sync.merge),
    path("id/", security.settings_page),
    path("id/revoke/<int:pk>/", security.revoke),
    path("recover/", security.recover),
    path("", views.hub),
    path("hub/pins/", views.pins),
    path("login/", views.account),
    path("register/", views.account, {"register": True}),
    path("logout/", views.sign_out),
    path("apps/<slug:app>/", views.workspace),
]
