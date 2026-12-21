from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from . import services
from .models import Identification, Place
from .serializers import (
    ConfirmSerializer,
    HistorySerializer,
    IdentificationSerializer,
    IdentifyRequestSerializer,
    PlaceSerializer,
)


class IdentifyView(APIView):
    parser_classes = [MultiPartParser]

    def post(self, request):
        serializer = IdentifyRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        identification = services.identify(request.user, serializer.validated_data["image"])
        data = IdentificationSerializer(identification, context={"request": request}).data
        return Response(data, status=status.HTTP_201_CREATED)


class ConfirmView(APIView):
    def post(self, request, pk):
        identification = get_object_or_404(Identification, pk=pk, user=request.user)
        serializer = ConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        identification = services.confirm(identification, serializer.validated_data["google_place_id"])
        return Response(IdentificationSerializer(identification, context={"request": request}).data)


class PlaceDetailView(generics.RetrieveAPIView):
    queryset = Place.objects.all()
    serializer_class = PlaceSerializer


class HistoryView(generics.ListAPIView):
    serializer_class = HistorySerializer

    def get_queryset(self):
        return Identification.objects.filter(user=self.request.user).select_related("place")
