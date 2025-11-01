from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('register/', views.user_register, name='register'),
    path('login/', auth_views.LoginView.as_view(template_name='registration/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('dashboard/', views.dashboard, name='dashboard'),
    path('create-invoice/', views.create_invoice, name='create_invoice'),
    path('view-invoices/', views.view_invoices, name='view_invoices'),
    path('invoice/<int:invoice_id>/', views.invoice_preview, name='invoice_preview'),
    path('edit-invoice/<int:invoice_id>/', views.edit_invoice, name='edit_invoice'),
    path('delete-invoice/<int:invoice_id>/', views.delete_invoice, name='delete_invoice'),
    path('download-pdf/<int:invoice_id>/', views.download_pdf, name='download_pdf'),
    path('send-email/<int:invoice_id>/', views.send_email, name='send_email'),
]