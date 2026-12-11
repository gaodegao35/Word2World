from django.urls import path
from . import views

urlpatterns = [
    path('login/', views.login_view, name='login'),
    path('register/', views.register_view, name='register'),
    path('post-login/', views.post_login_router, name='post_login_router'),
    path('logout/', views.logout_view, name='logout'),
    path('profile/', views.profile, name='profile'),
    path('onboarding/', views.onboarding, name='onboarding'),
    path('profile/edit/', views.edit_profile, name='edit_profile'),
    path('profile/followers/', views.followers_list, name='followers_list'),
    path('profile/following/', views.following_list, name='following_list'),
    path('user/<int:user_id>/', views.user_profile, name='user_profile'),
    path('user/<int:user_id>/followers/', views.user_followers_list, name='user_followers_list'),
    path('user/<int:user_id>/following/', views.user_following_list, name='user_following_list'),
    path('user/<int:user_id>/follow/', views.follow_user, name='follow_user'),
    path('user/<int:user_id>/unfollow/', views.unfollow_user, name='unfollow_user'),
    path('notifications/', views.notifications_view, name='notifications'),
    path('notifications/<int:pk>/read/', views.mark_notification_read, name='mark_notification_read'),
    path('settings/', views.settings_view, name='settings'),
]
