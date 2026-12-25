from django.urls import path

from . import views, security, sync

urlpatterns = [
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
