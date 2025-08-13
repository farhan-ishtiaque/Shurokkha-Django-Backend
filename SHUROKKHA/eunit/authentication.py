from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework.authentication import BaseAuthentication
from rest_framework import exceptions
from django.contrib.auth.models import AnonymousUser
from django.conf import settings
import jwt
from .models import eunitDriver

class EunitDriverWrapper:
    """
    Simple wrapper class to make eunitDriver compatible with Django's authentication system
    """
    def __init__(self, eunit_driver):
        self.eunit_driver = eunit_driver
        self.is_authenticated = True
        self.is_active = True
        self.is_anonymous = False
        # Copy basic attributes
        self.id = eunit_driver.id
        self.username = eunit_driver.username
        self.first_name = eunit_driver.first_name
        self.last_name = eunit_driver.last_name
        self.unit_id = eunit_driver.unit_id
        self.phone_number = eunit_driver.phone_number
        self.is_available = eunit_driver.is_available
        self.latitude = eunit_driver.latitude
        self.longitude = eunit_driver.longitude
        self.address = eunit_driver.address
    
    def __str__(self):
        return f"{self.first_name} {self.last_name} ({self.username})"

class EunitJWTAuthentication(BaseAuthentication):
    """
    Custom JWT authentication for eunit drivers
    """
    def authenticate(self, request):
        """
        Returns a two-tuple of `(user, token)` if a valid signature has been
        supplied using JWT-based authentication. Otherwise returns `None`.
        """
        header = self.get_header(request)
        if header is None:
            return None

        raw_token = self.get_raw_token(header)
        if raw_token is None:
            return None

        validated_token = self.get_validated_token(raw_token)
        user = self.get_user(validated_token)
        
        return (user, validated_token)

    def get_header(self, request):
        """
        Extracts the header containing the JSON web token from the given request.
        """
        header = request.META.get('HTTP_AUTHORIZATION')
        if isinstance(header, str):
            # Work around django test client oddness
            header = header.encode('iso-8859-1')

        return header

    def get_raw_token(self, header):
        """
        Extracts an unvalidated JSON web token from the given "Authorization"
        HTTP header value.
        """
        parts = header.split()

        if len(parts) == 0:
            # Empty AUTHORIZATION header sent
            return None

        if parts[0].decode('iso-8859-1') != 'Bearer':
            # Assume the header does not contain a JSON web token
            return None

        if len(parts) != 2:
            raise exceptions.AuthenticationFailed(
                'Authorization header must contain two space-delimited values',
                code='bad_authorization_header',
            )

        return parts[1]

    def get_validated_token(self, raw_token):
        """
        Validates an encoded JSON web token and returns a validated token
        wrapper object.
        """
        try:
            # Decode the JWT token using Django's SECRET_KEY
            payload = jwt.decode(
                raw_token, 
                settings.SECRET_KEY, 
                algorithms=['HS256'],
                options={"verify_exp": True}
            )
            return payload
        except jwt.ExpiredSignatureError:
            raise exceptions.AuthenticationFailed('Token has expired')
        except jwt.InvalidTokenError:
            raise exceptions.AuthenticationFailed('Invalid token')

    def get_user(self, validated_token):
        """
        Attempts to find and return a user using the given validated token.
        """
        try:
            user_id = validated_token.get('user_id')
            user_type = validated_token.get('user_type')
            
            if user_type == 'eunit_driver':
                eunit_driver = eunitDriver.objects.get(id=user_id)
                return EunitDriverWrapper(eunit_driver)
            else:
                raise exceptions.AuthenticationFailed('Invalid user type')
                
        except eunitDriver.DoesNotExist:
            raise exceptions.AuthenticationFailed('User not found')
        except (KeyError, TypeError):
            raise exceptions.AuthenticationFailed('Invalid token payload')
