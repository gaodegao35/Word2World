from django.urls import path
from . import views

urlpatterns = [
    path('community/', views.feed, name='feed'),
    path('community/suggest/', views.search_suggestions, name='community_search_suggest'),
    path('community/translate/', views.translate, name='translate'),
    path('community/post/<int:post_id>/', views.post_detail, name='post_detail'),
    path('community/post/<int:post_id>/comments/', views.post_comments, name='post_comments'),
    path('community/create/', views.create_post, name='create_post'),
    path('community/post/<int:post_id>/comment/', views.add_comment, name='add_comment'),
    path('community/post/<int:post_id>/like/', views.toggle_like, name='toggle_like'),
    path('community/post/<int:post_id>/delete/', views.delete_post, name='delete_post'),
    path('community/comment/<int:comment_id>/delete/', views.delete_comment, name='delete_comment'),
]
