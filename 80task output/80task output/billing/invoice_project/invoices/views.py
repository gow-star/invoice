from django.shortcuts import render

# Create your views here.
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import UserCreationForm
from django.contrib import messages
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.template.loader import render_to_string
from django.core.mail import EmailMessage
from django.conf import settings
import json
from datetime import date, timedelta
from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from io import BytesIO
from .models import Invoice, Customer, InvoiceItem
from .forms import InvoiceForm, CustomerForm, InvoiceItemFormSet

def home(request):
    return render(request, 'invoices/home.html')

def user_register(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            username = form.cleaned_data.get('username')
            messages.success(request, f'Account created for {username}!')
            return redirect('login')
    else:
        form = UserCreationForm()
    return render(request, 'registration/register.html', {'form': form})

@login_required
def dashboard(request):
    invoices = Invoice.objects.filter(user=request.user).order_by('-created_at')
    total_invoices = invoices.count()
    total_amount = sum(invoice.total_amount for invoice in invoices)
    paid_invoices = invoices.filter(status='paid').count()
    pending_invoices = invoices.exclude(status='paid').count()
    
    context = {
        'invoices': invoices[:10],  # Recent 10 invoices
        'total_invoices': total_invoices,
        'total_amount': total_amount,
        'paid_invoices': paid_invoices,
        'pending_invoices': pending_invoices,
    }
    return render(request, 'invoices/dashboard.html', context)

@login_required
def create_invoice(request):
    if request.method == 'POST':
        invoice_form = InvoiceForm(request.POST)
        customer_form = CustomerForm(request.POST)
        
        if invoice_form.is_valid() and customer_form.is_valid():
            # Create or get customer
            customer = customer_form.save()
            
            # Create invoice
            invoice = invoice_form.save(commit=False)
            invoice.user = request.user
            invoice.customer = customer
            invoice.save()
            
            # Handle invoice items from JSON
            items_data = json.loads(request.POST.get('items_data', '[]'))
            for item_data in items_data:
                InvoiceItem.objects.create(
                    invoice=invoice,
                    product_name=item_data['product_name'],
                    price=item_data['price'],
                    quantity=item_data['quantity']
                )
            
            messages.success(request, 'Invoice created successfully!')
            return redirect('invoice_preview', invoice_id=invoice.id)
    else:
        invoice_form = InvoiceForm()
        customer_form = CustomerForm()
    
    context = {
        'invoice_form': invoice_form,
        'customer_form': customer_form,
    }
    return render(request, 'invoices/create_invoice.html', context)

@login_required
def invoice_preview(request, invoice_id):
    invoice = get_object_or_404(Invoice, id=invoice_id, user=request.user)
    items = invoice.invoiceitem_set.all()
    context = {
        'invoice': invoice,
        'items': items,
    }
    return render(request, 'invoices/invoice_preview.html', context)

@login_required
def view_invoices(request):
    invoices = Invoice.objects.filter(user=request.user).order_by('-created_at')
    return render(request, 'invoices/view_invoices.html', {'invoices': invoices})

@login_required
def edit_invoice(request, invoice_id):
    invoice = get_object_or_404(Invoice, id=invoice_id, user=request.user)
    if request.method == 'POST':
        invoice_form = InvoiceForm(request.POST, instance=invoice)
        customer_form = CustomerForm(request.POST, instance=invoice.customer)
        
        if invoice_form.is_valid() and customer_form.is_valid():
            customer_form.save()
            invoice_form.save()
            
            # Update items
            invoice.invoiceitem_set.all().delete()
            items_data = json.loads(request.POST.get('items_data', '[]'))
            for item_data in items_data:
                InvoiceItem.objects.create(
                    invoice=invoice,
                    product_name=item_data['product_name'],
                    price=item_data['price'],
                    quantity=item_data['quantity']
                )
            
            messages.success(request, 'Invoice updated successfully!')
            return redirect('dashboard')
    else:
        invoice_form = InvoiceForm(instance=invoice)
        customer_form = CustomerForm(instance=invoice.customer)
        items = invoice.invoiceitem_set.all()
    
    context = {
        'invoice_form': invoice_form,
        'customer_form': customer_form,
        'invoice': invoice,
        'items': items,
        'editing': True,
    }
    return render(request, 'invoices/create_invoice.html', context)

@login_required
def delete_invoice(request, invoice_id):
    invoice = get_object_or_404(Invoice, id=invoice_id, user=request.user)
    if request.method == 'POST':
        invoice.delete()
        messages.success(request, 'Invoice deleted successfully!')
        return JsonResponse({'success': True})
    return JsonResponse({'success': False})

@login_required
def download_pdf(request, invoice_id):
    invoice = get_object_or_404(Invoice, id=invoice_id, user=request.user)
    items = invoice.invoiceitem_set.all()
    
    # Create PDF
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4)
    styles = getSampleStyleSheet()
    
    # Story container
    story = []
    
    # Title
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontSize=24,
        spaceAfter=30,
        textColor=colors.HexColor('#667eea')
    )
    story.append(Paragraph("INVOICE", title_style))
    story.append(Spacer(1, 12))
    
    # Invoice details
    details_data = [
        ['Invoice Number:', invoice.invoice_number],
        ['Date:', invoice.invoice_date.strftime('%Y-%m-%d')],
        ['Due Date:', invoice.due_date.strftime('%Y-%m-%d')],
        ['Status:', invoice.get_status_display()],
    ]
    
    details_table = Table(details_data, colWidths=[2*inch, 3*inch])
    details_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 12),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
    ]))
    story.append(details_table)
    story.append(Spacer(1, 24))
    
    # Customer details
    story.append(Paragraph("Bill To:", styles['Heading3']))
    customer_info = f"""
    {invoice.customer.name}<br/>
    {invoice.customer.email}<br/>
    {invoice.customer.phone}<br/>
    {invoice.customer.address}
    """
    story.append(Paragraph(customer_info, styles['Normal']))
    story.append(Spacer(1, 24))
    
    # Items table
    items_data = [['Product', 'Price', 'Quantity', 'Total']]
    for item in items:
        items_data.append([
            item.product_name,
            f'₹{item.price}',
            str(item.quantity),
            f'₹{item.total}'
        ])
    
    items_table = Table(items_data, colWidths=[3*inch, 1.5*inch, 1*inch, 1.5*inch])
    items_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#667eea')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, 0), 14),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black)
    ]))
    story.append(items_table)
    story.append(Spacer(1, 24))
    
    # Summary
    summary_data = [
        ['Subtotal:', f'₹{invoice.subtotal}'],
        [f'GST ({invoice.gst_rate}%):', f'₹{invoice.gst_amount}'],
        ['Total:', f'₹{invoice.total_amount}'],
    ]
    
    summary_table = Table(summary_data, colWidths=[4*inch, 2*inch])
    summary_table.setStyle(TableStyle([
        ('ALIGN', (0, 0), (-1, -1), 'RIGHT'),
        ('FONTNAME', (0, -1), (-1, -1), 'Helvetica-Bold'),
        ('FONTSIZE', (0, -1), (-1, -1), 14),
        ('LINEABOVE', (0, -1), (-1, -1), 2, colors.black),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
    ]))
    story.append(summary_table)
    
    # Build PDF
    doc.build(story)
    buffer.seek(0)
    
    response = HttpResponse(buffer.getvalue(), content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="invoice_{invoice.invoice_number}.pdf"'
    return response

@login_required
def send_email(request, invoice_id):
    if request.method == 'POST':
        invoice = get_object_or_404(Invoice, id=invoice_id, user=request.user)
        
        # Generate PDF
        buffer = BytesIO()
        # ... (same PDF generation code as above)
        
        # Send email
        subject = f'Invoice {invoice.invoice_number}'
        message = f'''
        Dear {invoice.customer.name},
        
        Please find attached your invoice.
        
        Invoice Number: {invoice.invoice_number}
        Amount: ₹{invoice.total_amount}
        Due Date: {invoice.due_date}
        
        Thank you for your business!
        
        Best regards,
        Vetri Invoice System
        '''
        
        email = EmailMessage(
            subject,
            message,
            settings.DEFAULT_FROM_EMAIL,
            [invoice.customer.email],
        )
        email.attach(f'invoice_{invoice.invoice_number}.pdf', buffer.getvalue(), 'application/pdf')
        
        try:
            email.send()
            messages.success(request, 'Invoice sent successfully!')
            return JsonResponse({'success': True})
        except Exception as e:
            messages.error(request, f'Failed to send email: {str(e)}')
            return JsonResponse({'success': False, 'error': str(e)})
    
    return JsonResponse({'success': False})
