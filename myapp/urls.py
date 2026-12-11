from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    path("", views.campaign_list, name="campaign-list"),
    path("c/<int:pk>/", views.campaign_detail, name="campaign-detail"),
    path("c/<int:pk>/donate/", views.donate, name="donate"),
    path("c/<int:pk>/comment/", views.comment_add, name="comment-add"),
    path("c/<int:pk>/update/", views.campaign_update_post, name="campaign-update"),
    path("start/", views.campaign_create, name="campaign-create"),
    path("donate/callback/", views.donate_callback, name="donate-callback"),
    path("signup/", views.signup, name="signup"),
    path("login/", auth_views.LoginView.as_view(template_name="login.html"), name="login"),
    path("logout/", auth_views.LogoutView.as_view(next_page="campaign-list"), name="logout"),
    path("account/", views.account_dashboard, name="account-dashboard"),
    path("c/<int:pk>/edit/", views.campaign_edit, name="campaign-edit"),
    path("c/<int:pk>/delete/", views.campaign_delete, name="campaign-delete"),
    path("media/<int:pk>/delete/", views.media_delete, name="media-delete"),
]