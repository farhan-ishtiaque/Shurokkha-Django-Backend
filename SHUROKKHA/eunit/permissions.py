from rest_framework.permissions import BasePermission
from .authentication import EunitDriverWrapper

class IsEunitDriver(BasePermission):
    """
    Permission class for eunit drivers
    """
    def has_permission(self, request, view):
        # Check if user is authenticated and is an eunit driver
        return (
            request.user and 
            hasattr(request.user, 'is_authenticated') and
            request.user.is_authenticated and
            (isinstance(request.user, EunitDriverWrapper) or hasattr(request.user, 'eunit_driver'))
        )
