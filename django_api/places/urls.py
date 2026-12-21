from django.urls import path

from .views import ConfirmView, HistoryView, IdentifyView, PlaceDetailView

urlpatterns = [
    path("identify", IdentifyView.as_view(), name="identify"),
    path("identify/<int:pk>/confirm", ConfirmView.as_view(), name="identify-confirm"),
    path("places/<int:pk>", PlaceDetailView.as_view(), name="place-detail"),
    path("history", HistoryView.as_view(), name="history"),
]
