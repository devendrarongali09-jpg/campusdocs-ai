from django.conf import settings
from django.shortcuts import render


def home(request):
    return render(request, "home.html")
def home(request):
    environment = "Development" if settings.DEBUG else "Production"
    return render(request, "home.html", {"environment": environment})