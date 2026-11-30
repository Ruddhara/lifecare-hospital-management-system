import csv
from datetime import date, datetime, timedelta
from django.http import HttpResponse
from django.utils import timezone


def parse_date_range(request):
    """
    Parses and validates date filter parameters from a GET request.
    Supports preset ranges ('today', 'this_week', 'this_month', 'this_year', 'all_time')
    and custom 'start_date' and 'end_date' values formatted as YYYY-MM-DD.
    
    Returns:
        dict with keys:
            - start_date (datetime.date or None)
            - end_date (datetime.date or None)
            - preset (str: 'today', 'this_week', 'this_month', 'this_year', 'custom', 'all_time')
            - start_date_str (str or '')
            - end_date_str (str or '')
            - error (str or None)
    """
    today = timezone.now().date()
    preset = request.GET.get('preset', '').strip().lower()
    start_str = request.GET.get('start_date', '').strip()
    end_str = request.GET.get('end_date', '').strip()

    start_date = None
    end_date = None
    error = None

    if preset == 'today':
        start_date = today
        end_date = today
    elif preset == 'this_week':
        # Monday to Sunday of the current week
        start_date = today - timedelta(days=today.weekday())
        end_date = start_date + timedelta(days=6)
    elif preset == 'this_month':
        start_date = date(today.year, today.month, 1)
        if today.month == 12:
            end_date = date(today.year + 1, 1, 1) - timedelta(days=1)
        else:
            end_date = date(today.year, today.month + 1, 1) - timedelta(days=1)
    elif preset == 'this_year':
        start_date = date(today.year, 1, 1)
        end_date = date(today.year, 12, 31)
    elif preset == 'all_time':
        start_date = None
        end_date = None
    elif start_str or end_str:
        # Custom date range
        preset = 'custom'
        if start_str:
            try:
                start_date = datetime.strptime(start_str, '%Y-%m-%d').date()
            except ValueError:
                error = "Invalid start date format. Please use YYYY-MM-DD."
        if end_str:
            try:
                end_date = datetime.strptime(end_str, '%Y-%m-%d').date()
            except ValueError:
                error = "Invalid end date format. Please use YYYY-MM-DD."

        if start_date and end_date and start_date > end_date:
            error = "Start date cannot be after end date."
            # Reset dates to prevent returning invalid ranges
            start_date = None
            end_date = None
    else:
        # Default fallback: This month if not specified, or all_time
        preset = 'all_time'
        start_date = None
        end_date = None

    return {
        'start_date': start_date,
        'end_date': end_date,
        'preset': preset,
        'start_date_str': start_date.strftime('%Y-%m-%d') if start_date else '',
        'end_date_str': end_date.strftime('%Y-%m-%d') if end_date else '',
        'error': error,
    }


def export_csv(filename_prefix, headers, rows):
    """
    Utility to stream a well-formatted CSV download response with column headers and rows.
    """
    timestamp = timezone.now().strftime('%Y%m%d_%H%M%S')
    filename = f"{filename_prefix}_{timestamp}.csv"

    response = HttpResponse(content_type='text/csv; charset=utf-8')
    response['Content-Disposition'] = f'attachment; filename="{filename}"'

    writer = csv.writer(response)
    writer.writerow(headers)
    for row in rows:
        writer.writerow(row)

    return response
