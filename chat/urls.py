from django.urls import path
from . import views

urlpatterns = [
    path('chat/', views.chat_main, name='chat_main'),
    path('chat/suggest/', views.search_suggestions, name='chat_search_suggest'),
    path('chat/with/<int:user_id>/', views.start_chat, name='start_chat'),
]
