from django.urls import path
from . import views

urlpatterns = [
    path('groups/', views.group_list, name='meetup-group-list'),
    path('groups/categories/', views.group_categories, name='meetup-group-categories'),
    path('groups/mine/', views.my_groups, name='meetup-my-groups'),
    path('groups/create/', views.group_create, name='meetup-group-create'),
    path('groups/<int:group_id>/join/', views.group_join, name='meetup-group-join'),

    path('events/', views.event_list, name='meetup-event-list'),
    path('events/mine/', views.my_events, name='meetup-my-events'),
    path('events/create/', views.event_create, name='meetup-event-create'),
    path('events/<int:event_id>/delete/', views.event_delete, name='meetup-event-delete'),
    path('events/<int:event_id>/upload-image/', views.event_upload_image, name='meetup-event-upload-image'),
    path('events/<int:event_id>/boost/approve/', views.event_boost_approve, name='meetup-boost-approve'),
    path('events/<int:event_id>/boost/complete/', views.event_boost_complete, name='meetup-boost-complete'),
    path('events/<int:event_id>/rsvp/', views.rsvp_create, name='meetup-rsvp-create'),
    path('events/<int:event_id>/attendees/', views.event_attendees, name='meetup-event-attendees'),

    path('rsvps/<int:rsvp_id>/approve/', views.rsvp_approve_payment, name='meetup-rsvp-approve'),
    path('rsvps/<int:rsvp_id>/complete/', views.rsvp_complete_payment, name='meetup-rsvp-complete'),
    path('rsvps/<int:rsvp_id>/cancel/', views.rsvp_cancel, name='meetup-rsvp-cancel'),
    path('rsvps/<int:rsvp_id>/review/', views.event_review_create, name='meetup-rsvp-review'),
    path('rsvps/mine/', views.my_rsvps, name='meetup-my-rsvps'),

    path('wallet/balance/', views.wallet_balance, name='meetup-wallet-balance'),
    path('wallet/ledger/', views.wallet_ledger, name='meetup-wallet-ledger'),
    path('wallet/withdraw/', views.wallet_withdraw, name='meetup-wallet-withdraw'),
    path('wallet/withdrawals/', views.wallet_withdrawals, name='meetup-wallet-withdrawals'),
    path('admin/revenue-summary/', views.admin_revenue_summary, name='meetup-admin-revenue'),

    # Keep last - group/event detail by slug
    path('groups/<slug:slug>/', views.group_detail, name='meetup-group-detail'),
    path('events/<slug:slug>/', views.event_detail, name='meetup-event-detail'),
]
