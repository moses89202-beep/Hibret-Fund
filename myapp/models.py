from django.conf import settings
from django.db import models
from django.urls import reverse


class Campaign(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        ACTIVE = "active", "Active"
        PAUSED = "paused", "Paused"
        COMPLETED = "completed", "Completed"

    organizer = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="campaigns",
    )
    title = models.CharField(max_length=200)
    story = models.TextField()
    goal_amount = models.DecimalField(max_digits=12, decimal_places=2)

    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)
    end_date = models.DateField(blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        return self.title

    @property
    def total_raised(self):
        return self.donations.filter(status="successful").aggregate(
            total=models.Sum("amount")
        )["total"] or 0

    @property
    def progress_percent(self):
        if not self.goal_amount:
            return 0
        return min(round(self.total_raised / self.goal_amount * 100), 100)

    @property
    def cover_image(self):
        """Helper to get the first uploaded image to use as a thumbnail"""
        first_image = self.media.filter(file_type="image").first()
        return first_image.file if first_image else None

    def get_absolute_url(self):
        return reverse("campaign-detail", args=[self.pk])
    

class CampaignMedia(models.Model):
    class MediaType(models.TextChoices):
        IMAGE = "image", "Image"
        VIDEO = "video", "Video"
        AUDIO = "audio", "Audio"
        DOCUMENT = "document", "Document"
        ARCHIVE = "archive", "Archive / Zip"

    campaign = models.ForeignKey(
        Campaign, on_delete=models.CASCADE, related_name="media"
    )
    file = models.FileField(upload_to="campaigns/media/")
    file_type = models.CharField(max_length=20, choices=MediaType.choices, default=MediaType.IMAGE)
    title = models.CharField(max_length=100, blank=True, help_text="Optional label for this file")
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("uploaded_at",)

    def __str__(self):
        return f"{self.get_file_type_display()} - {self.campaign.title}"
        
    def save(self, *args, **kwargs):
        # Auto-detect file type based on extension before saving
        if self.file:
            ext = self.file.name.split('.')[-1].lower()
            if ext in ['jpg', 'jpeg', 'png', 'gif', 'webp', 'svg']:
                self.file_type = self.MediaType.IMAGE
            elif ext in ['mp4', 'webm', 'ogg', 'mov']:
                self.file_type = self.MediaType.VIDEO
            elif ext in ['mp3', 'wav', 'aac']:
                self.file_type = self.MediaType.AUDIO
            elif ext in ['pdf', 'doc', 'docx', 'xls', 'xlsx', 'ppt', 'pptx', 'txt']:
                self.file_type = self.MediaType.DOCUMENT
            elif ext in ['zip', 'rar', '7z', 'tar', 'gz']:
                self.file_type = self.MediaType.ARCHIVE
        super().save(*args, **kwargs)

class Donation(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SUCCESSFUL = "successful", "Successful"
        FAILED = "failed", "Failed"

    campaign = models.ForeignKey(
        Campaign, on_delete=models.CASCADE, related_name="donations"
    )
    donor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )
    donor_name = models.CharField(max_length=100, blank=True)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    message = models.TextField(blank=True)
    is_anonymous = models.BooleanField(default=False)

    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    provider = models.CharField(max_length=30, blank=True)
    transaction_id = models.CharField(max_length=100, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        return f"{self.display_name} → {self.campaign.title} ({self.amount})"

    @property
    def display_name(self):
        if self.is_anonymous:
            return "Anonymous"
        if self.donor:
            return self.donor.get_username()
        return self.donor_name or "Guest"


class CampaignUpdate(models.Model):
    campaign = models.ForeignKey(
        Campaign, on_delete=models.CASCADE, related_name="updates"
    )
    title = models.CharField(max_length=200)
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        return self.title


class Comment(models.Model):
    campaign = models.ForeignKey(
        Campaign, on_delete=models.CASCADE, related_name="comments"
    )
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("-created_at",)