from django.urls import path

from . import views

urlpatterns = [
    path("", views.setup, name="setup"),
    path("chat/<int:session_id>/", views.chat, name="chat"),
    path("chat/<int:session_id>/message/", views.message, name="message"),
    path("download/candidates.xlsx", views.download_master, name="download_master"),
]
