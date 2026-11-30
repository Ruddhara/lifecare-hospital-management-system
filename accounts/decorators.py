from functools import wraps
from django.contrib import messages
from django.shortcuts import redirect
from django.urls import reverse


def role_required(allowed_roles):
    """
    Decorator for views that checks whether the logged-in user belongs to one
    of the allowed roles. If not, they are redirected to an access denied page.
    """
    if isinstance(allowed_roles, str):
        allowed_roles = [allowed_roles]

    # Standardize to uppercase strings
    allowed_roles = [r.upper() for r in allowed_roles]

    def decorator(view_func):
        @wraps(view_func)
        def _wrapped_view(request, *args, **kwargs):
            if not request.user.is_authenticated:
                messages.warning(request, "Please log in to access this page.")
                return redirect(f"{reverse('login')}?next={request.path}")

            user_role = getattr(request.user, 'role', '').upper()
            if user_role not in allowed_roles:
                messages.error(
                    request,
                    f"Access Denied: You do not have permission to view that resource. (Required role: {', '.join(allowed_roles)})"
                )
                return redirect('access_denied')

            return view_func(request, *args, **kwargs)
        return _wrapped_view
    return decorator


def admin_required(view_func):
    """Decorator restricting access exclusively to administrators."""
    return role_required(['ADMIN'])(view_func)


def doctor_required(view_func):
    """Decorator restricting access exclusively to doctors."""
    return role_required(['DOCTOR'])(view_func)


def patient_required(view_func):
    """Decorator restricting access exclusively to patients."""
    return role_required(['PATIENT'])(view_func)


def can_view_patient_data(user, patient):
    """
    Object-level security check:
    Returns True if user is ADMIN, or DOCTOR, or the Patient themselves.
    Prevents patients from viewing other patients' medical records.
    """
    if not user.is_authenticated:
        return False
    if user.role in ['ADMIN', 'DOCTOR']:
        return True
    return hasattr(user, 'patient_profile') and user.patient_profile.id == patient.id


def can_access_doctor_data(user, doctor):
    """
    Object-level security check:
    Returns True if user is ADMIN, or the Doctor themselves.
    Prevents doctors from modifying unrelated doctor records.
    """
    if not user.is_authenticated:
        return False
    if user.role == 'ADMIN':
        return True
    return hasattr(user, 'doctor_profile') and user.doctor_profile.id == doctor.id
