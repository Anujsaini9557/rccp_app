from django.urls import path
from .views import home, login, new_mps, mps_validate,get_rccp_plan

urlpatterns = [
    path('', home, name='home'),
    path('login/', login, name='login'),
    path('accounts/login/',login,name='login'),
    path('new_mps/',new_mps,name='new_mps'),
    path('mps_val/',mps_validate,name='mps_validate'),
    path('mps_val/rccp_plan/',get_rccp_plan,name='get_rccp_plan'),

]