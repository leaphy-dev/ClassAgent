from django.shortcuts import render, redirect
from django.contrib.auth.mixins import LoginRequiredMixin
from django.views import View

class ChatView(LoginRequiredMixin,View):
    def get(self,request):
        return render(request,"chat.html")