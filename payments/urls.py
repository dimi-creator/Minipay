from django.urls import path

from . import views

urlpatterns = [
    path("accounts/", views.AccountCreateView.as_view()),
    path("accounts/<int:account_id>/balance/", views.BalanceView.as_view()),
    path("accounts/<int:account_id>/payments/", views.PaymentCreateListView.as_view()),
    path("payments/<uuid:reference>/", views.PaymentDetailView.as_view()),
]