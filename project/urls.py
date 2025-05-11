from django.urls import path, include

urlpatterns = [
    path('', include('home.urls', namespace='home')),
    path('game/', include('game.urls', namespace='game')),
]
