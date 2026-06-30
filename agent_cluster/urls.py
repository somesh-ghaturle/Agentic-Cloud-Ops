from django.urls import path

from . import views

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("api/start/", views.start_workflow, name="start_workflow"),
    path("api/approve/<str:thread_id>/", views.approve_action, name="approve_action"),
    path("api/reject/<str:thread_id>/", views.reject_action, name="reject_action"),
]
