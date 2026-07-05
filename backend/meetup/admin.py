from django.contrib import admin
from django.utils import timezone
from .models import OrganizerProfile, Group, GroupMembership, Event, RSVP, EventReview, MeetupWithdrawal


@admin.register(OrganizerProfile)
class OrganizerProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'name', 'created_at')
    search_fields = ('user__username', 'name')


@admin.register(Group)
class GroupAdmin(admin.ModelAdmin):
    list_display = ('name', 'organizer', 'category', 'city', 'members_count', 'is_active', 'created_at')
    list_filter = ('category', 'is_active', 'city')
    search_fields = ('name', 'organizer__username', 'city')


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ('title', 'group', 'organizer', 'event_date', 'price_pi', 'is_active', 'is_boosted')
    list_filter = ('is_active', 'is_boosted', 'is_online', 'city')
    search_fields = ('title', 'organizer__username', 'city')


@admin.register(RSVP)
class RSVPAdmin(admin.ModelAdmin):
    list_display = ('event', 'attendee', 'status', 'price_paid_pi', 'ticket_code', 'created_at')
    list_filter = ('status',)
    search_fields = ('ticket_code', 'event__title', 'attendee__username')


@admin.register(EventReview)
class EventReviewAdmin(admin.ModelAdmin):
    list_display = ('event', 'attendee', 'rating', 'created_at')
    list_filter = ('rating',)


@admin.register(MeetupWithdrawal)
class MeetupWithdrawalAdmin(admin.ModelAdmin):
    list_display = ('id', 'organizer', 'amount', 'pi_wallet_address', 'status', 'tx_id', 'requested_at', 'processed_at')
    list_filter = ('status',)
    search_fields = ('organizer__username', 'pi_wallet_address', 'tx_id')
    actions = ['mark_approved', 'mark_rejected']

    def mark_approved(self, request, queryset):
        updated = queryset.exclude(tx_id='').exclude(tx_id__isnull=True).update(status='approved', processed_at=timezone.now())
        skipped = queryset.count() - updated
        if skipped:
            self.message_user(request, f'{updated} approved. {skipped} skipped - enter a tx_id first.')
        else:
            self.message_user(request, f'{updated} withdrawal(s) approved.')
    mark_approved.short_description = 'Mark as approved (requires tx_id already entered)'

    def mark_rejected(self, request, queryset):
        updated = queryset.update(status='rejected', processed_at=timezone.now())
        self.message_user(request, f'{updated} withdrawal(s) rejected.')
    mark_rejected.short_description = 'Mark as rejected'
