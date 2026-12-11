from django.urls import path

from .views import (
    CancelOrderView,
    CheckoutConfigView,
    OrderDetailView,
    OrderListCreateView,
    PaymentWebhookView,
    PayOrderView,
    QuoteView,
)

urlpatterns = [
    path('',                 OrderListCreateView.as_view(), name='order_list_create'),
    path('config/',          CheckoutConfigView.as_view(),  name='checkout_config'),
    path('quote/',           QuoteView.as_view(),           name='order_quote'),
    path('payment/webhook/', PaymentWebhookView.as_view(),  name='payment_webhook'),
    path('<int:pk>/',        OrderDetailView.as_view(),     name='order_detail'),
    path('<int:pk>/cancel/', CancelOrderView.as_view(),     name='order_cancel'),
    path('<int:pk>/pay/',    PayOrderView.as_view(),        name='order_pay'),
]
