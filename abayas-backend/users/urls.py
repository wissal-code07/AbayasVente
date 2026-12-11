from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from .views import (
    AddressDetailView,
    AddressListCreateView,
    ChangePasswordView,
    CustomTokenObtainPairView,
    LogoutView,
    PasswordResetConfirmView,
    PasswordResetRequestView,
    ProfileView,
    RegisterView,
    SetDefaultAddressView,
)

urlpatterns = [
    # Authentification
    path('login/',           CustomTokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('login/refresh/',   TokenRefreshView.as_view(),          name='token_refresh'),
    path('logout/',          LogoutView.as_view(),                name='logout'),
    path('register/',        RegisterView.as_view(),              name='register'),
    path('password-reset/',         PasswordResetRequestView.as_view(), name='password_reset'),
    path('password-reset/confirm/', PasswordResetConfirmView.as_view(), name='password_reset_confirm'),

    # Profil
    path('profile/',         ProfileView.as_view(),               name='profile'),
    path('change-password/', ChangePasswordView.as_view(),        name='change_password'),

    # Adresses
    path('addresses/',                      AddressListCreateView.as_view(),  name='address_list'),
    path('addresses/<int:pk>/',             AddressDetailView.as_view(),      name='address_detail'),
    path('addresses/<int:pk>/set-default/', SetDefaultAddressView.as_view(), name='address_set_default'),
]
