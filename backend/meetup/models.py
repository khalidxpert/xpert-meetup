from django.db import models
from django.contrib.auth.models import User
from django.utils.text import slugify


class OrganizerProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='meetup_organizer_profile')
    name = models.CharField(max_length=150, blank=True)
    bio = models.TextField(blank=True)
    pi_wallet_address = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.user.username} - {self.name or "Organizer"}'


class Group(models.Model):
    CATEGORY_CHOICES = [
        ('tech', 'Tech & Programming'), ('business', 'Business & Networking'),
        ('sports', 'Sports & Fitness'), ('arts', 'Arts & Culture'),
        ('music', 'Music'), ('food', 'Food & Drink'), ('education', 'Education & Learning'),
        ('social', 'Social & Hobbies'), ('other', 'Other'),
    ]

    organizer = models.ForeignKey(User, on_delete=models.CASCADE, related_name='meetup_groups')
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    category = models.CharField(max_length=15, choices=CATEGORY_CHOICES, default='other')
    description = models.TextField(blank=True)
    cover_image = models.ImageField(upload_to='meetup/groups/', blank=True, null=True)
    city = models.CharField(max_length=100, blank=True, db_index=True)
    is_active = models.BooleanField(default=True)
    members_count = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name)[:200]
            slug = base_slug
            counter = 1
            while Group.objects.filter(slug=slug).exists():
                slug = f'{base_slug}-{counter}'
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name


class GroupMembership(models.Model):
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name='memberships')
    member = models.ForeignKey(User, on_delete=models.CASCADE, related_name='meetup_memberships')
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('group', 'member')


class Event(models.Model):
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name='events')
    organizer = models.ForeignKey(User, on_delete=models.CASCADE, related_name='meetup_events')
    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    description = models.TextField(blank=True)
    cover_image = models.ImageField(upload_to='meetup/events/', blank=True, null=True)

    is_online = models.BooleanField(default=False)
    location = models.CharField(max_length=300, blank=True)
    city = models.CharField(max_length=100, blank=True, db_index=True)
    online_link = models.URLField(blank=True)

    event_date = models.DateTimeField(db_index=True)
    duration_minutes = models.PositiveIntegerField(default=60)

    price_pi = models.FloatField(default=0)  # 0 = free event
    max_attendees = models.PositiveIntegerField(default=50)

    is_active = models.BooleanField(default=True)
    is_boosted = models.BooleanField(default=False)
    boost_expires = models.DateTimeField(null=True, blank=True)
    boost_pi_paid = models.FloatField(default=0)

    views_count = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.title)[:200]
            slug = base_slug
            counter = 1
            while Event.objects.filter(slug=slug).exists():
                slug = f'{base_slug}-{counter}'
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def attendees_count(self):
        return self.rsvps.filter(status='going').count()

    def __str__(self):
        return f'{self.title} ({self.event_date.date()})'


class RSVP(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending Payment'),
        ('going', 'Going'),
        ('waitlist', 'Waitlisted'),
        ('cancelled', 'Cancelled'),
    ]

    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='rsvps')
    attendee = models.ForeignKey(User, on_delete=models.CASCADE, related_name='meetup_rsvps')
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='going')

    price_paid_pi = models.FloatField(default=0)
    platform_commission_pi = models.FloatField(default=0)
    payment_id = models.CharField(max_length=200, blank=True)
    txid = models.CharField(max_length=200, blank=True)
    ticket_code = models.CharField(max_length=20, blank=True, unique=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = ('event', 'attendee')

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if not self.ticket_code:
            self.ticket_code = f'EV{self.id:06d}'
            super().save(update_fields=['ticket_code'])

    def __str__(self):
        return f'{self.attendee.username} -> {self.event.title} ({self.status})'


class EventReview(models.Model):
    rsvp = models.OneToOneField(RSVP, on_delete=models.CASCADE, related_name='review')
    attendee = models.ForeignKey(User, on_delete=models.CASCADE)
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name='reviews')
    rating = models.IntegerField(default=5)
    comment = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'{self.attendee.username} -> {self.event.title} ({self.rating}★)'


class MeetupWithdrawal(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending review'),
        ('approved', 'Approved and paid'),
        ('rejected', 'Rejected'),
    ]

    organizer = models.ForeignKey(User, on_delete=models.CASCADE, related_name='meetup_withdrawals')
    amount = models.FloatField()
    pi_wallet_address = models.CharField(max_length=200)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='pending')
    tx_id = models.CharField(max_length=200, blank=True, null=True)

    requested_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    def __str__(self):
        return f'{self.organizer.username} - {self.amount} Pi ({self.status})'
