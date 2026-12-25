from django.urls import path

from . import views

urlpatterns = [
    path("", views.hub),
    path("login/", views.account),
    path("register/", views.account, {"register": True}),
    path("logout/", views.sign_out),
    path("apps/<slug:app>/", views.workspace),
]
