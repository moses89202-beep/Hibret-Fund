from django.contrib import admin
from django.utils.html import format_html
from django.utils import timezone

from .models import Campaign, Donation, CampaignUpdate, Comment, CampaignMedia


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _has_extra(model):
    """Return True if the model has the optional `extra` JSONField."""
    return any(f.name == "extra" for f in model._meta.get_fields())


# ---------------------------------------------------------------------------
# Inlines
# ---------------------------------------------------------------------------
class CampaignMediaInline(admin.TabularInline):
    model = CampaignMedia
    extra = 1
    fields = ("file", "title", "file_type")
    readonly_fields = ("file_type",)


class CampaignUpdateInline(admin.TabularInline):
    model = CampaignUpdate
    extra = 0
    fields = ("title", "body", "created_at")
    readonly_fields = ("created_at",)


class DonationInline(admin.TabularInline):
    model = Donation
    extra = 0
    fields = ("donor", "donor_name", "amount", "status", "provider", "is_anonymous", "created_at")
    readonly_fields = ("created_at",)
    show_change_link = True


# ---------------------------------------------------------------------------
# Campaign
# ---------------------------------------------------------------------------
@admin.register(Campaign)
class CampaignAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "organizer",
        "goal_amount_display",
        "total_raised_display",
        "progress_bar",
        "status",
        "created_at",
        "is_ended",
    )
    list_filter = ("status", "created_at", "end_date")
    search_fields = ("title", "story", "organizer__username", "organizer__email")
    list_select_related = ("organizer",)
    date_hierarchy = "created_at"
    ordering = ("-created_at",)
    readonly_fields = (
        "total_raised_display",
        "progress_bar",
        "created_at",
    )
    autocomplete_fields = ("organizer",)
    inlines = (CampaignMediaInline, CampaignUpdateInline, DonationInline)

    fieldsets = (
        ("Basics", {
            "fields": ("title", "organizer", "story"),
        }),
        ("Goals & dates", {
            "fields": ("goal_amount", "status", "end_date"),
        }),
        ("Progress", {
            "fields": ("total_raised_display", "progress_bar"),
        }),
        ("Meta", {
            "fields": ("created_at",),
            "classes": ("collapse",),
        }),
    )

    # ----- custom columns -----
    @admin.display(description="Goal (ETB)", ordering="goal_amount")
    def goal_amount_display(self, obj):
        return f"{obj.goal_amount:,.0f}"

    @admin.display(description="Raised (ETB)")
    def total_raised_display(self, obj):
        return f"{obj.total_raised:,.0f}"

    @admin.display(description="Progress")
    def progress_bar(self, obj):
        pct = obj.progress_percent
        color = "#198754" if pct >= 100 else "#0d6efd"
        return format_html(
            '<div style="background:#e9ecef;border-radius:4px;width:140px;height:14px;overflow:hidden;">'
            '<div style="background:{color};width:{pct}%;height:100%;"></div></div>'
            '<span style="font-size:11px;color:#666;">&nbsp;{pct}%</span>',
            color=color, pct=pct,
        )

    @admin.display(boolean=True, description="Ended?")
    def is_ended(self, obj):
        return bool(obj.end_date and obj.end_date < timezone.now().date())

    # ----- actions -----
    actions = (
        "approve_campaigns", 
        "unapprove_campaigns", 
        "complete_campaigns", 
        "draft_campaigns"
    )

    @admin.action(description="✅ Approve selected campaigns (make ACTIVE)")
    def approve_campaigns(self, request, queryset):
        updated = queryset.update(status=Campaign.Status.ACTIVE)
        self.message_user(request, f"{updated} campaign(s) approved and now live.")

    @admin.action(description="🚫 Unapprove selected campaigns (back to DRAFT)")
    def unapprove_campaigns(self, request, queryset):
        updated = queryset.update(status=Campaign.Status.DRAFT)
        self.message_user(request, f"{updated} campaign(s) sent back to draft.")

    @admin.action(description="Set selected campaigns to COMPLETED")
    def complete_campaigns(self, request, queryset):
        updated = queryset.update(status=Campaign.Status.COMPLETED)
        self.message_user(request, f"{updated} campaign(s) marked completed.")

    @admin.action(description="Set selected campaigns to DRAFT")
    def draft_campaigns(self, request, queryset):
        updated = queryset.update(status=Campaign.Status.DRAFT)
        self.message_user(request, f"{updated} campaign(s) moved to draft.")

    # ----- forms: add optional extra JSON field if present -----
    def get_fieldsets(self, request, obj=None):
        fieldsets = super().get_fieldsets(request, obj)
        if _has_extra(Campaign):
            fieldsets = list(fieldsets) + [
                ("Extras (flexible attributes)", {
                    "fields": ("extra",),
                    "classes": ("collapse",),
                }),
            ]
        return fieldsets


# ---------------------------------------------------------------------------
# CampaignMedia (Optional: Register it separately too)
# ---------------------------------------------------------------------------
@admin.register(CampaignMedia)
class CampaignMediaAdmin(admin.ModelAdmin):
    list_display = ("campaign", "title", "file_type", "uploaded_at")
    list_filter = ("file_type", "uploaded_at")
    search_fields = ("title", "campaign__title")
    list_select_related = ("campaign",)
    readonly_fields = ("uploaded_at", "file_type")


# ---------------------------------------------------------------------------
# Donation
# ---------------------------------------------------------------------------
@admin.register(Donation)
class DonationAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "campaign_link",
        "display_name",
        "amount_display",
        "status",
        "status_badge",
        "provider",
        "is_anonymous",
        "created_at",
    )
    list_filter = ("status", "provider", "is_anonymous", "created_at")
    search_fields = (
        "campaign__title",
        "donor__username",
        "donor__email",
        "donor_name",
        "transaction_id",
        "message",
    )
    list_select_related = ("campaign", "donor")
    date_hierarchy = "created_at"
    ordering = ("-created_at",)
    readonly_fields = ("created_at", "transaction_id")
    autocomplete_fields = ("campaign", "donor")

    fieldsets = (
        ("Donation", {
            "fields": ("campaign", "donor", "donor_name", "amount", "message", "is_anonymous"),
        }),
        ("Payment", {
            "fields": ("status", "provider", "transaction_id"),
        }),
        ("Meta", {
            "fields": ("created_at",),
            "classes": ("collapse",),
        }),
    )

    @admin.display(description="Campaign", ordering="campaign__title")
    def campaign_link(self, obj):
        return obj.campaign.title

    @admin.display(description="Amount (ETB)", ordering="amount")
    def amount_display(self, obj):
        return f"{obj.amount:,.0f}"

    @admin.display(description="Status")
    def status_badge(self, obj):
        colors = {
            Donation.Status.SUCCESSFUL: "#198754",
            Donation.Status.PENDING: "#fd7e14",
            Donation.Status.FAILED: "#dc3545",
        }
        return format_html(
            '<span style="background:{};color:#fff;padding:2px 8px;border-radius:10px;font-size:11px;">{}</span>',
            colors.get(obj.status, "#6c757d"), obj.get_status_display(),
        )

    actions = ("mark_successful", "mark_failed", "mark_pending")

    @admin.action(description="Mark selected donations SUCCESSFUL")
    def mark_successful(self, request, queryset):
        updated = queryset.update(status=Donation.Status.SUCCESSFUL)
        self.message_user(request, f"{updated} donation(s) marked successful.")

    @admin.action(description="Mark selected donations FAILED")
    def mark_failed(self, request, queryset):
        updated = queryset.update(status=Donation.Status.FAILED)
        self.message_user(request, f"{updated} donation(s) marked failed.")

    @admin.action(description="Mark selected donations PENDING")
    def mark_pending(self, request, queryset):
        updated = queryset.update(status=Donation.Status.PENDING)
        self.message_user(request, f"{updated} donation(s) reset to pending.")


# ---------------------------------------------------------------------------
# CampaignUpdate
# ---------------------------------------------------------------------------
@admin.register(CampaignUpdate)
class CampaignUpdateAdmin(admin.ModelAdmin):
    list_display = ("title", "campaign", "created_at")
    list_filter = ("created_at",)
    search_fields = ("title", "body", "campaign__title")
    list_select_related = ("campaign",)
    autocomplete_fields = ("campaign",)


# ---------------------------------------------------------------------------
# Comment
# ---------------------------------------------------------------------------
@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ("author", "campaign", "body_preview", "created_at")
    list_filter = ("created_at",)
    search_fields = ("body", "author__username", "campaign__title")
    list_select_related = ("author", "campaign")
    autocomplete_fields = ("campaign", "author")
    readonly_fields = ("created_at",)

    @admin.display(description="Comment")
    def body_preview(self, obj):
        return obj.body[:80] + ("…" if len(obj.body) > 80 else "")


# ---------------------------------------------------------------------------
# Admin site branding
# ---------------------------------------------------------------------------
admin.site.site_header = "Hibret-Fund Admin"
admin.site.site_title = "Hibret-Fund"
admin.site.index_title = "Manage campaigns & donations"