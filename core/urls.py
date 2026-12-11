from django.urls import path
from . import views

urlpatterns = [
    path('', views.landing, name='landing'),
    path('w2w/', views.w2w_main, name='w2w_main'),
    path('w2w/tutorial/', views.w2w_tutorial, name='w2w_tutorial'),
    path('w2w/transcript/', views.transcript, name='transcript'),
    path('w2w/start/', views.w2w_start_match, name='w2w_start_match'),
    path('w2w/random-match/', views.w2w_random_match, name='w2w_random_match'),
    path('w2w/chat/', views.w2w_chat, name='w2w_chat'),
    path('w2w/daily/session/', views.w2w_daily_session, name='w2w_daily_session'),
    path('w2w/partner/<int:user_id>/', views.w2w_partner_summary, name='w2w_partner_summary'),
]
