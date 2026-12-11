import requests
import re
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .forms import (
    CampaignForm,
    DonationForm,
    CommentForm,
    CampaignUpdateForm,
    SignUpForm,
    UserUpdateForm
)
from .models import Campaign, CampaignMedia, Donation



def campaign_list(request):
    campaigns = Campaign.objects.filter(status=Campaign.Status.ACTIVE).select_related("organizer")
    return render(request, "campaign_list.html", {"campaigns": campaigns})


@never_cache
def campaign_detail(request, pk):
    campaign = get_object_or_404(Campaign.objects.select_related("organizer"), pk=pk)
    
    # Check if user is owner or staff to view inactive campaigns
    is_owner_or_staff = (
        request.user.is_authenticated
        and (request.user == campaign.organizer or request.user.is_staff)
    )
    if campaign.status != Campaign.Status.ACTIVE and not is_owner_or_staff:
        raise Http404("Campaign not found")

    tx_ref = request.GET.get("tx_ref")
    if tx_ref:
        try:
            donation = Donation.objects.get(id=tx_ref, campaign=campaign)
            if donation.status == Donation.Status.PENDING:
                # Verify with Chapa API
                verify_url = f"https://api.chapa.co/v1/transaction/verify/{tx_ref}"
                headers = {"Authorization": f"Bearer {settings.CHAPA_SECRET_KEY}"}
                response = requests.get(verify_url, headers=headers)
                res_data = response.json()

                if res_data.get("status") == "success" and res_data["data"]["status"] == "success":
                    donation.status = Donation.Status.SUCCESSFUL
                    donation.provider = "chapa"
                    donation.transaction_id = res_data["data"].get("reference", "")
                    donation.save()
                    messages.success(request, "Thank you! Your donation was successful.")
                    
                    # Redirect to clean URL to prevent re-verification
                    return redirect("campaign-detail", pk=campaign.pk)
        except Donation.DoesNotExist:
            pass
    # --- END VERIFICATION ---

    # Fetch data for the page
    donations = campaign.donations.filter(status=Donation.Status.SUCCESSFUL).order_by('-created_at')[:20]
    comments = campaign.comments.select_related("author").order_by("-created_at")[:50]
    updates = campaign.updates.all().order_by("-created_at")[:10]

    # Instantiate forms
    donation_form = DonationForm(user=request.user)
    comment_form = CommentForm()
    update_form = CampaignUpdateForm() if request.user == campaign.organizer else None

    return render(request, "campaign_detail.html", {
        "campaign": campaign,
        "donations": donations,
        "comments": comments,
        "updates": updates,
        "donation_form": donation_form,
        "comment_form": comment_form,
        "update_form": update_form,
        "is_owner_or_staff": is_owner_or_staff,
    })


# -------------------------------------------------------------------
# Donation & Payment Views
# -------------------------------------------------------------------

def donate(request, pk):
    campaign = get_object_or_404(Campaign, pk=pk, status=Campaign.Status.ACTIVE)

    if request.method == "POST":
        form = DonationForm(request.POST, user=request.user)
        if form.is_valid():
            if not settings.CHAPA_SECRET_KEY:
                messages.error(request, "Payment gateway is not configured properly. Please contact support.")
                return redirect("campaign-detail", pk=campaign.pk)
            
            with transaction.atomic():
                donation = form.save(commit=False)
                donation.campaign = campaign
                if request.user.is_authenticated:
                    donation.donor = request.user
                donation.status = Donation.Status.PENDING
                donation.save()

                # --- CHAPA INTEGRATION ---
                url = "https://api.chapa.co/v1/transaction/initialize"
                headers = {
                    "Authorization": f"Bearer {settings.CHAPA_SECRET_KEY}",
                    "Content-Type": "application/json"
                }
                
                # Chapa requires an email. Use placeholder if user has none.
                email = "hibretfund@gmail.com"
                if donation.donor and donation.donor.email:
                    email = donation.donor.email
                
                # Split name for Chapa's first_name / last_name fields
                name_parts = donation.display_name.split(" ", 1)
                first_name = name_parts[0]
                last_name = name_parts[1] if len(name_parts) > 1 else "Donor"

                clean_title = re.sub(r'[^a-zA-Z0-9\-_\. ]', '', campaign.title)[:16]
                if not clean_title.strip():
                    clean_title = "Donation"
                
                payload = {
                    "amount": str(donation.amount),
                    "currency": "ETB",
                    "email": email,
                    "first_name": first_name,
                    "last_name": last_name,
                    "tx_ref": str(donation.id),
                    "callback_url": settings.CHAPA_CALLBACK_URL,
                    "return_url": f"{request.build_absolute_uri(campaign.get_absolute_url())}?tx_ref={donation.id}&status=success",
                    "customization": {
                        "title": clean_title, # Use the sanitized title here
                        "description": "Hibret-Fund Donation"
                    }
                }

                response = requests.post(url, json=payload, headers=headers)
                res_data = response.json()

                if res_data.get("status") == "success":
                    checkout_url = res_data["data"]["checkout_url"]
                    return redirect(checkout_url)
                else:
                    messages.error(request, f"Payment initialization failed: {res_data.get('message')}")
                    donation.delete()
                    return redirect("donate", pk=campaign.pk)

        else:
            messages.error(request, "Please fix the errors below.")
    else:
        form = DonationForm(user=request.user)

    return render(request, "donate.html", {"campaign": campaign, "form": form})

@csrf_exempt
def donate_callback(request):
    
    if request.method == "GET":
        tx_ref = request.GET.get("tx_ref")
        status = request.GET.get("status")

        if status == "success" and tx_ref:
            try:
                donation = Donation.objects.get(id=tx_ref)
                
                # Verify with Chapa API
                verify_url = f"https://api.chapa.co/v1/transaction/verify/{tx_ref}"
                headers = {"Authorization": f"Bearer {settings.CHAPA_SECRET_KEY}"}
                response = requests.get(verify_url, headers=headers)
                res_data = response.json()

                if res_data.get("status") == "success" and res_data["data"]["status"] == "success":
                    donation.status = Donation.Status.SUCCESSFUL
                    donation.provider = "chapa"
                    donation.transaction_id = res_data["data"].get("reference", "")
                    donation.save()
                    
                    messages.success(request, "Thank you! Your donation was successful.")
                    return redirect("campaign-detail", pk=donation.campaign.pk)
                else:
                    messages.error(request, "Payment verification failed.")
                    return redirect("campaign-detail", pk=donation.campaign.pk)
            except Donation.DoesNotExist:
                pass
        
    return HttpResponse("Callback received", status=200)


# -------------------------------------------------------------------
# Campaign Management Views
# -------------------------------------------------------------------

@login_required
def campaign_create(request):
    if request.method == "POST":
        form = CampaignForm(request.POST) 
        
        if form.is_valid():
            campaign = form.save(commit=False)
            campaign.organizer = request.user
            campaign.status = Campaign.Status.DRAFT
            campaign.save()
            
            files = request.FILES.getlist('media_files')
            
            for f in files:
                CampaignMedia.objects.create(
                    campaign=campaign, 
                    file=f,
                    title=f.name[:100]
                )
            messages.success(request, "Campaign submitted! An admin will review it shortly.")
            return redirect("campaign-detail", pk=campaign.pk)
    else:
        form = CampaignForm()

    return render(request, "campaign_form.html", {"form": form, "action": "Create"})


@login_required
def campaign_update_post(request, pk):
    campaign = get_object_or_404(Campaign, pk=pk, organizer=request.user)
    if request.method == "POST":
        form = CampaignUpdateForm(request.POST)
        if form.is_valid():
            update = form.save(commit=False)
            update.campaign = campaign
            update.save()
            messages.success(request, "Update posted.")
    return redirect("campaign-detail", pk=campaign.pk)


# -------------------------------------------------------------------
# Comments
# -------------------------------------------------------------------

@login_required
@require_POST
def comment_add(request, pk):
    campaign = get_object_or_404(Campaign, pk=pk)
    form = CommentForm(request.POST)
    if form.is_valid():
        comment = form.save(commit=False)
        comment.campaign = campaign
        comment.author = request.user
        comment.save()
    return redirect("campaign-detail", pk=campaign.pk)


# -------------------------------------------------------------------
# Authentication
# -------------------------------------------------------------------

def signup(request):
    if request.method == "POST":
        form = SignUpForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, "Welcome to Hibret-Fund!")
            return redirect("campaign-list")
    else:
        form = SignUpForm()
    return render(request, "signup.html", {"form": form})


# ---------- Account Dashboard ----------

@login_required
def account_dashboard(request):
    user_campaigns = request.user.campaigns.all().order_by('-created_at')
    
    if request.method == "POST":
        form = UserUpdateForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Your profile has been updated!")
            return redirect("account-dashboard")
    else:
        form = UserUpdateForm(instance=request.user)

    return render(request, "account_dashboard.html", {
        "campaigns": user_campaigns,
        "form": form
    })

@login_required
@require_POST
def media_delete(request, pk):
    media = get_object_or_404(CampaignMedia, pk=pk, campaign__organizer=request.user)
    campaign_pk = media.campaign.pk
    media.delete()
    messages.success(request, "Media file deleted.")
    return redirect("campaign-edit", pk=campaign_pk)


@login_required
def campaign_edit(request, pk):
    campaign = get_object_or_404(Campaign, pk=pk, organizer=request.user)
    
    if request.method == "POST":
        form = CampaignForm(request.POST, request.FILES, instance=campaign)
        
        if form.is_valid():
            campaign = form.save(commit=False)
            is_active = request.POST.get("is_active") == "on"
            
            if campaign.status in [Campaign.Status.ACTIVE, Campaign.Status.PAUSED]:
                if is_active:
                    campaign.status = Campaign.Status.ACTIVE
                else:
                    campaign.status = Campaign.Status.PAUSED
            
            campaign.save()
            
            files = request.FILES.getlist('media_files')
            for f in files:
                CampaignMedia.objects.create(
                    campaign=campaign, 
                    file=f,
                    title=f.name[:100]
                )
                
            if not is_active and campaign.status == Campaign.Status.PAUSED:
                messages.warning(request, "Campaign saved and suspended. Donations are paused.")
            else:
                messages.success(request, "Campaign updated successfully.")
                
            return redirect("account-dashboard")
    else:
        form = CampaignForm(instance=campaign)

    return render(request, "campaign_form.html", {
        "form": form, 
        "action": "Edit", 
        "campaign": campaign,
        "existing_media": campaign.media.all()
    })

@login_required
@require_POST
def campaign_delete(request, pk):
    campaign = get_object_or_404(Campaign, pk=pk, organizer=request.user)
    campaign.delete()
    messages.success(request, "Campaign deleted successfully.")
    return redirect("account-dashboard")