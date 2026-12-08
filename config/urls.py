from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import path

from knowledge_base.views import ask, define_selected_term, retrieve, developer_tools, monitoring, saved_answers

urlpatterns = [
    path("", ask, name="ask"),
    path("saved/", saved_answers, name="saved_answers"),
    path("api/define/", define_selected_term, name="define_selected_term"),
    path("accounts/login/", auth_views.LoginView.as_view(), name="login"),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("developer/", developer_tools, name="developer_tools"),
    path("developer/monitoring/", monitoring, name="monitoring"),
    path("admin/", admin.site.urls),
    path("api/retrieve/", retrieve, name="retrieve"),
]
