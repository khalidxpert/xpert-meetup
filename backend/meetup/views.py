import os
import requests
from datetime import timedelta
from django.db.models import Sum, Count
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response

from .models import OrganizerProfile, Group, GroupMembership, Event, RSVP, EventReview, MeetupWithdrawal

PI_API_KEY = os.getenv('PI_API_KEY', '')
PI_API_URL = 'https://api.minepi.com/v2'
PLATFORM_COMMISSION_PERCENT = 5


# ==================== GROUPS ====================

@api_view(['GET'])
@permission_classes([AllowAny])
def group_list(request):
    category = request.GET.get('category', '')
    city = request.GET.get('city', '')
    search = request.GET.get('search', '')

    groups = Group.objects.filter(is_active=True).select_related('organizer')
    if category:
        groups = groups.filter(category=category)
    if city:
        groups = groups.filter(city__icontains=city)
    if search:
        groups = groups.filter(name__icontains=search)

    data = []
    for g in groups.order_by('-members_count', '-created_at'):
        data.append({
            'id': g.id, 'slug': g.slug, 'name': g.name, 'category': g.category,
            'city': g.city, 'cover_image': g.cover_image.url if g.cover_image else None,
            'members_count': g.members_count, 'organizer_username': g.organizer.username,
            'upcoming_events': g.events.filter(is_active=True, event_date__gte=timezone.now()).count(),
        })
    return Response({'groups': data})


@api_view(['GET'])
@permission_classes([AllowAny])
def group_categories(request):
    cats = (
        Group.objects.filter(is_active=True)
        .values('category')
        .annotate(count=Count('id'))
        .order_by('-count')
    )
    return Response({'categories': [{'name': c['category'], 'count': c['count']} for c in cats]})


@api_view(['GET'])
@permission_classes([AllowAny])
def group_detail(request, slug):
    try:
        g = Group.objects.select_related('organizer').get(slug=slug, is_active=True)
    except Group.DoesNotExist:
        return Response({'error': 'Group not found'}, status=404)

    events = g.events.filter(is_active=True).order_by('event_date')
    is_member = False
    if request.user.is_authenticated:
        is_member = GroupMembership.objects.filter(group=g, member=request.user).exists()

    return Response({
        'id': g.id, 'slug': g.slug, 'name': g.name, 'category': g.category,
        'description': g.description, 'city': g.city,
        'cover_image': g.cover_image.url if g.cover_image else None,
        'members_count': g.members_count, 'organizer_username': g.organizer.username,
        'is_member': is_member,
        'events': [{
            'id': e.id, 'slug': e.slug, 'title': e.title, 'event_date': e.event_date,
            'price_pi': e.price_pi, 'is_online': e.is_online, 'city': e.city,
            'attendees_count': e.attendees_count(), 'max_attendees': e.max_attendees,
        } for e in events],
    })


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def group_create(request):
    data = request.data
    group = Group.objects.create(
        organizer=request.user,
        name=data.get('name', ''),
        category=data.get('category', 'other'),
        description=data.get('description', ''),
        city=data.get('city', ''),
    )
    GroupMembership.objects.create(group=group, member=request.user)
    group.members_count = 1
    group.save(update_fields=['members_count'])
    return Response({'success': True, 'id': group.id, 'slug': group.slug})


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def group_join(request, group_id):
    try:
        group = Group.objects.get(id=group_id, is_active=True)
    except Group.DoesNotExist:
        return Response({'error': 'Group not found'}, status=404)

    membership, created = GroupMembership.objects.get_or_create(group=group, member=request.user)
    if created:
        group.members_count += 1
        group.save(update_fields=['members_count'])
    return Response({'success': True})


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def my_groups(request):
    organized = Group.objects.filter(organizer=request.user)
    joined = Group.objects.filter(memberships__member=request.user).exclude(organizer=request.user)
    return Response({
        'organized': [{'id': g.id, 'slug': g.slug, 'name': g.name, 'members_count': g.members_count} for g in organized],
        'joined': [{'id': g.id, 'slug': g.slug, 'name': g.name, 'members_count': g.members_count} for g in joined],
    })


# ==================== EVENTS ====================

@api_view(['GET'])
@permission_classes([AllowAny])
def event_list(request):
    city = request.GET.get('city', '')
    search = request.GET.get('search', '')
    group_id = request.GET.get('group', '')

    events = Event.objects.filter(is_active=True, event_date__gte=timezone.now()).select_related('organizer', 'group')
    if city:
        events = events.filter(city__icontains=city)
    if search:
        events = events.filter(title__icontains=search)
    if group_id:
        events = events.filter(group_id=group_id)

    events = list(events)

    interest_keywords = []
    if request.user.is_authenticated:
        try:
            from core.models import UserProfile
            profile = UserProfile.objects.filter(user=request.user).first()
            if profile and profile.interests:
                interest_keywords = [w.strip().lower() for w in profile.interests.split(',') if w.strip()]
        except Exception:
            interest_keywords = []

    def relevance(e):
        if not interest_keywords:
            return 0
        haystack = f'{e.group.category} {e.title} {e.description} {e.city}'.lower()
        return sum(1 for kw in interest_keywords if kw in haystack)

    events.sort(key=lambda e: (not e.is_boosted, -relevance(e), e.event_date.timestamp()))

    data = []
    for e in events:
        data.append({
            'id': e.id, 'slug': e.slug, 'title': e.title,
            'group_name': e.group.name, 'category': e.group.category,
            'cover_image': e.cover_image.url if e.cover_image else None,
            'is_online': e.is_online, 'city': e.city, 'event_date': e.event_date,
            'price_pi': e.price_pi, 'is_boosted': e.is_boosted,
            'organizer_username': e.organizer.username,
            'attendees_count': e.attendees_count(), 'max_attendees': e.max_attendees,
            'matched_interest': relevance(e) > 0,
        })
    return Response({'events': data, 'personalized': bool(interest_keywords)})


@api_view(['GET'])
@permission_classes([AllowAny])
def event_detail(request, slug):
    try:
        e = Event.objects.select_related('organizer', 'group').get(slug=slug, is_active=True)
    except Event.DoesNotExist:
        return Response({'error': 'Event not found'}, status=404)

    e.views_count += 1
    e.save(update_fields=['views_count'])

    my_rsvp_status = None
    if request.user.is_authenticated:
        rsvp = RSVP.objects.filter(event=e, attendee=request.user).first()
        if rsvp:
            my_rsvp_status = rsvp.status

    reviews = EventReview.objects.filter(event=e).order_by('-created_at')
    avg_rating = round(sum(r.rating for r in reviews) / reviews.count(), 1) if reviews else 0

    return Response({
        'id': e.id, 'slug': e.slug, 'title': e.title, 'description': e.description,
        'group_name': e.group.name, 'group_slug': e.group.slug, 'category': e.group.category,
        'cover_image': e.cover_image.url if e.cover_image else None,
        'is_online': e.is_online, 'location': e.location, 'city': e.city, 'online_link': e.online_link if my_rsvp_status == 'going' else '',
        'event_date': e.event_date, 'duration_minutes': e.duration_minutes,
        'price_pi': e.price_pi, 'max_attendees': e.max_attendees,
        'is_boosted': e.is_boosted, 'organizer_username': e.organizer.username,
        'attendees_count': e.attendees_count(), 'my_rsvp_status': my_rsvp_status,
        'avg_rating': avg_rating, 'total_reviews': reviews.count(),
        'reviews': [{
            'reviewer': r.attendee.username, 'rating': r.rating, 'comment': r.comment, 'created_at': r.created_at,
        } for r in reviews[:20]],
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def my_events(request):
    events = Event.objects.filter(organizer=request.user).order_by('-event_date')
    data = [{
        'id': e.id, 'slug': e.slug, 'title': e.title, 'event_date': e.event_date,
        'price_pi': e.price_pi, 'is_active': e.is_active, 'is_boosted': e.is_boosted,
        'cover_image': e.cover_image.url if e.cover_image else None,
        'attendees_count': e.attendees_count(), 'max_attendees': e.max_attendees,
    } for e in events]
    return Response({'events': data})


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def event_create(request):
    data = request.data
    group_id = data.get('group_id')
    try:
        group = Group.objects.get(id=group_id, organizer=request.user)
    except Group.DoesNotExist:
        return Response({'error': 'You can only create events for your own group'}, status=403)

    event = Event.objects.create(
        group=group, organizer=request.user,
        title=data.get('title', ''),
        description=data.get('description', ''),
        is_online=data.get('is_online', False),
        location=data.get('location', ''),
        city=data.get('city', ''),
        online_link=data.get('online_link', ''),
        event_date=data.get('event_date'),
        duration_minutes=data.get('duration_minutes', 60),
        price_pi=data.get('price_pi', 0),
        max_attendees=data.get('max_attendees', 50),
    )
    return Response({'success': True, 'id': event.id, 'slug': event.slug})


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def event_upload_image(request, event_id):
    try:
        event = Event.objects.get(id=event_id, organizer=request.user)
    except Event.DoesNotExist:
        return Response({'error': 'Event not found'}, status=404)

    image = request.FILES.get('image')
    if not image:
        return Response({'error': 'image is required'}, status=400)
    event.cover_image = image
    event.save()
    return Response({'success': True, 'cover_image': event.cover_image.url})


@api_view(['DELETE'])
@permission_classes([IsAuthenticated])
def event_delete(request, event_id):
    try:
        event = Event.objects.get(id=event_id, organizer=request.user)
    except Event.DoesNotExist:
        return Response({'error': 'Event not found'}, status=404)
    event.delete()
    return Response({'success': True})


# ==================== EVENT BOOST ====================

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def event_boost_approve(request, event_id):
    try:
        Event.objects.get(id=event_id, organizer=request.user)
    except Event.DoesNotExist:
        return Response({'error': 'Event not found'}, status=404)

    payment_id = request.data.get('payment_id')
    if not payment_id:
        return Response({'error': 'payment_id required'}, status=400)

    try:
        resp = requests.post(
            f'{PI_API_URL}/payments/{payment_id}/approve',
            headers={'Authorization': f'Key {PI_API_KEY}'},
            timeout=10,
        )
        resp.raise_for_status()
    except requests.RequestException as e:
        return Response({'error': 'Pi approval failed', 'detail': str(e)}, status=400)

    return Response({'status': 'approved'})


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def event_boost_complete(request, event_id):
    try:
        event = Event.objects.get(id=event_id, organizer=request.user)
    except Event.DoesNotExist:
        return Response({'error': 'Event not found'}, status=404)

    payment_id = request.data.get('payment_id')
    txid = request.data.get('txid')
    amount = request.data.get('amount', 0)
    days = int(request.data.get('days', 7))
    if not payment_id or not txid:
        return Response({'error': 'payment_id and txid required'}, status=400)

    try:
        resp = requests.post(
            f'{PI_API_URL}/payments/{payment_id}/complete',
            headers={'Authorization': f'Key {PI_API_KEY}'},
            json={'txid': txid},
            timeout=10,
        )
        resp.raise_for_status()
    except requests.RequestException as e:
        return Response({'error': 'Pi completion failed', 'detail': str(e)}, status=400)

    event.is_boosted = True
    event.boost_expires = timezone.now() + timedelta(days=days)
    event.boost_pi_paid = amount
    event.save()

    return Response({'status': 'boosted', 'boost_expires': event.boost_expires})


# ==================== RSVP ====================

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def rsvp_create(request, event_id):
    """For free events, this directly RSVPs. For paid events, it creates a pending RSVP to be paid via Pi."""
    try:
        event = Event.objects.select_related('group').get(id=event_id, is_active=True)
    except Event.DoesNotExist:
        return Response({'error': 'Event not found'}, status=404)

    if event.organizer_id == request.user.id:
        return Response({'error': "You can't RSVP to your own event"}, status=400)

    if RSVP.objects.filter(event=event, attendee=request.user).exclude(status='cancelled').exists():
        return Response({'error': 'You already have an RSVP for this event'}, status=400)

    status_val = 'going' if event.attendees_count() < event.max_attendees else 'waitlist'

    if event.price_pi and event.price_pi > 0:
        rsvp = RSVP.objects.create(event=event, attendee=request.user, status='pending', price_paid_pi=event.price_pi)
        return Response({'success': True, 'rsvp_id': rsvp.id, 'requires_payment': True, 'price_pi': event.price_pi})
    else:
        rsvp = RSVP.objects.create(event=event, attendee=request.user, status=status_val)
        return Response({'success': True, 'rsvp_id': rsvp.id, 'requires_payment': False, 'status': status_val})


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def rsvp_approve_payment(request, rsvp_id):
    try:
        rsvp = RSVP.objects.get(id=rsvp_id, attendee=request.user)
    except RSVP.DoesNotExist:
        return Response({'error': 'RSVP not found'}, status=404)

    payment_id = request.data.get('payment_id')
    if not payment_id:
        return Response({'error': 'payment_id required'}, status=400)

    try:
        resp = requests.post(
            f'{PI_API_URL}/payments/{payment_id}/approve',
            headers={'Authorization': f'Key {PI_API_KEY}'},
            timeout=10,
        )
        resp.raise_for_status()
    except requests.RequestException as e:
        return Response({'error': 'Pi approval failed', 'detail': str(e)}, status=400)

    rsvp.payment_id = payment_id
    rsvp.save()
    return Response({'status': 'approved'})


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def rsvp_complete_payment(request, rsvp_id):
    try:
        rsvp = RSVP.objects.select_related('event').get(id=rsvp_id, attendee=request.user)
    except RSVP.DoesNotExist:
        return Response({'error': 'RSVP not found'}, status=404)

    payment_id = request.data.get('payment_id')
    txid = request.data.get('txid')
    if not payment_id or not txid:
        return Response({'error': 'payment_id and txid required'}, status=400)

    try:
        resp = requests.post(
            f'{PI_API_URL}/payments/{payment_id}/complete',
            headers={'Authorization': f'Key {PI_API_KEY}'},
            json={'txid': txid},
            timeout=10,
        )
        resp.raise_for_status()
    except requests.RequestException as e:
        return Response({'error': 'Pi completion failed', 'detail': str(e)}, status=400)

    rsvp.txid = txid
    rsvp.status = 'going' if rsvp.event.attendees_count() < rsvp.event.max_attendees else 'waitlist'
    rsvp.paid_at = timezone.now()
    rsvp.platform_commission_pi = round(rsvp.price_paid_pi * (PLATFORM_COMMISSION_PERCENT / 100), 6)
    rsvp.save()

    return Response({'status': rsvp.status, 'ticket_code': rsvp.ticket_code})


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def rsvp_cancel(request, rsvp_id):
    try:
        rsvp = RSVP.objects.get(id=rsvp_id, attendee=request.user)
    except RSVP.DoesNotExist:
        return Response({'error': 'RSVP not found'}, status=404)

    rsvp.status = 'cancelled'
    rsvp.save()
    return Response({'success': True})


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def my_rsvps(request):
    rsvps = RSVP.objects.filter(attendee=request.user).exclude(status='cancelled').select_related('event').order_by('-created_at')
    data = [{
        'id': r.id, 'ticket_code': r.ticket_code, 'event_id': r.event.id, 'event_title': r.event.title,
        'event_slug': r.event.slug, 'event_date': r.event.event_date, 'status': r.status,
        'price_paid_pi': r.price_paid_pi,
    } for r in rsvps]
    return Response({'rsvps': data})


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def event_attendees(request, event_id):
    try:
        event = Event.objects.get(id=event_id, organizer=request.user)
    except Event.DoesNotExist:
        return Response({'error': 'Event not found'}, status=404)

    rsvps = RSVP.objects.filter(event=event).exclude(status='cancelled').select_related('attendee')
    data = [{
        'attendee_username': r.attendee.username, 'status': r.status,
        'ticket_code': r.ticket_code, 'price_paid_pi': r.price_paid_pi,
    } for r in rsvps]
    return Response({'attendees': data})


# ==================== REVIEWS ====================

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def event_review_create(request, rsvp_id):
    try:
        rsvp = RSVP.objects.get(id=rsvp_id, attendee=request.user)
    except RSVP.DoesNotExist:
        return Response({'error': 'RSVP not found'}, status=404)

    if rsvp.status != 'going':
        return Response({'error': 'You can only review events you attended'}, status=400)

    if hasattr(rsvp, 'review'):
        return Response({'error': 'You already reviewed this event'}, status=400)

    rating = int(request.data.get('rating', 5))
    comment = request.data.get('comment', '')

    EventReview.objects.create(rsvp=rsvp, attendee=request.user, event=rsvp.event, rating=rating, comment=comment)
    return Response({'success': True})


# ==================== WALLET ====================

def _organizer_balance(user):
    completed = RSVP.objects.filter(event__organizer=user, status='going', price_paid_pi__gt=0)
    net_total = sum((r.price_paid_pi - r.platform_commission_pi) for r in completed)
    reserved = MeetupWithdrawal.objects.filter(organizer=user, status__in=['pending', 'approved']).aggregate(total=Sum('amount'))['total'] or 0
    return round(net_total - reserved, 6)


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def wallet_balance(request):
    completed = RSVP.objects.filter(event__organizer=request.user, status='going', price_paid_pi__gt=0)
    total_earned = sum((r.price_paid_pi - r.platform_commission_pi) for r in completed)
    return Response({
        'available_balance_pi': _organizer_balance(request.user),
        'total_earned_pi': round(total_earned, 6),
    })


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def wallet_ledger(request):
    rsvps = RSVP.objects.filter(event__organizer=request.user, status='going', price_paid_pi__gt=0).select_related('event', 'attendee').order_by('-paid_at')
    entries = [{
        'rsvp_id': r.id, 'ticket_code': r.ticket_code, 'event_title': r.event.title,
        'attendee': r.attendee.username, 'gross_pi': r.price_paid_pi, 'commission_pi': r.platform_commission_pi,
        'net_pi': round(r.price_paid_pi - r.platform_commission_pi, 6), 'date': r.paid_at,
    } for r in rsvps]
    return Response({'entries': entries})


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def wallet_withdraw(request):
    try:
        amount = float(request.data.get('amount', 0))
    except (TypeError, ValueError):
        return Response({'error': 'Invalid amount'}, status=400)

    wallet_address = request.data.get('pi_wallet_address', '').strip()
    if not wallet_address:
        return Response({'error': 'pi_wallet_address is required'}, status=400)

    balance = _organizer_balance(request.user)
    if amount <= 0 or amount > balance:
        return Response({'error': f'Amount exceeds your available balance of {balance} Pi.'}, status=400)

    withdrawal = MeetupWithdrawal.objects.create(
        organizer=request.user, amount=amount, pi_wallet_address=wallet_address, status='pending',
    )
    return Response({'success': True, 'id': withdrawal.id})


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def wallet_withdrawals(request):
    withdrawals = MeetupWithdrawal.objects.filter(organizer=request.user).order_by('-requested_at')
    data = [{
        'id': w.id, 'amount': w.amount, 'status': w.status, 'tx_id': w.tx_id, 'requested_at': w.requested_at,
    } for w in withdrawals]
    return Response({'withdrawals': data})


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def admin_revenue_summary(request):
    if not request.user.is_staff:
        return Response({'error': 'Forbidden'}, status=403)

    commission_total = RSVP.objects.filter(status='going').aggregate(total=Sum('platform_commission_pi'))['total'] or 0
    pending_withdrawals = MeetupWithdrawal.objects.filter(status='pending').aggregate(total=Sum('amount'))['total'] or 0
    paid_withdrawals = MeetupWithdrawal.objects.filter(status='approved').aggregate(total=Sum('amount'))['total'] or 0

    return Response({
        'platform_commission_pi': round(commission_total, 6),
        'pending_withdrawals_pi': round(pending_withdrawals, 6),
        'paid_out_pi': round(paid_withdrawals, 6),
    })
