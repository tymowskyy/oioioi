from django.db.models import Q
from django.utils.translation import gettext_lazy as _

from oioioi.base.utils.query_helpers import (
    Q_always_false,
    Q_always_true,
)
from oioioi.contests.models import Contest, ContestPermission

OBSERVER_PERM = "contests.contest_observer"
ADMIN_PERMS = ("contests.contest_owner", "contests.contest_admin", "contests.contest_basicadmin")

# Perm -> ContestPermission rows that grant it (owner implies admin implies basicadmin). Others: only their own row.
_IMPLIED_BY = {
    "contests.contest_admin": ("contests.contest_owner", "contests.contest_admin"),
    "contests.contest_basicadmin": ADMIN_PERMS,
}


class ContestPermissionsAuthBackend:
    """Grants contest permissions from :class:`ContestPermission` rows.

    On a locked contest no admin level is granted; holders of an admin level get
    ``contest_observer`` instead. ``has_perm`` and ``filter_for_perm`` must stay in step.
    """

    description = _("Contests permissions")
    supports_authentication = False

    def authenticate(self, request, **kwargs):
        return None

    def _get_permission_objects_list_for_user(self, user):
        if not hasattr(user, "_contest_perms_cache"):
            user._contest_perms_cache = set(ContestPermission.objects.filter(user=user).values_list("contest", "permission"))
        return user._contest_perms_cache

    def _contest_ids_with_any(self, user, perms):
        return [contest_id for contest_id, contest_perm in self._get_permission_objects_list_for_user(user) if contest_perm in perms]

    def filter_for_perm(self, obj_class, perm, user):
        """Provides a :class:`django.db.models.Q` expression which can be used
        to filter `obj_class` queryset for objects `o` such that
        `has_perm(user, perm, o)` is True.
        """
        if not user.is_authenticated or not user.is_active:
            return Q_always_false()
        if obj_class is Contest:
            if user.is_superuser:
                return Q_always_true()
            query = Q(id__in=self._contest_ids_with_any(user, _IMPLIED_BY.get(perm, (perm,))))
            # Writing the query as above avoids somewhat costly joins in `visible_contests`.
            # It also greatly simplifies the query itself, as most users have no
            # ContestPermission objects and the rest often has only one type of permission.
            # Django is smart enough to eliminate empty `__in` filters.
            # query = Q(contestpermission__permission=perm, contestpermission__user=user)
            if perm in ADMIN_PERMS:
                query &= Q(is_locked=False)
            elif perm == OBSERVER_PERM:
                query |= Q(id__in=self._contest_ids_with_any(user, ADMIN_PERMS), is_locked=True)
            return query
        return Q_always_false()

    def has_perm(self, user_obj, perm, obj=None):
        if not user_obj.is_authenticated or not user_obj.is_active:
            return False
        if obj is None or not isinstance(obj, Contest):
            return False
        perms = self._get_permission_objects_list_for_user(user_obj)
        if obj.is_locked:
            if perm in ADMIN_PERMS:
                return False
            if perm == OBSERVER_PERM and any((obj.id, admin_perm) in perms for admin_perm in ADMIN_PERMS):
                return True
        return any((obj.id, granting_perm) in perms for granting_perm in _IMPLIED_BY.get(perm, (perm,)))
