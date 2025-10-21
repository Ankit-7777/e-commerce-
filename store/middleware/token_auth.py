from django.utils.functional import SimpleLazyObject
from django.contrib.auth.models import AnonymousUser
from rest_framework.authentication import TokenAuthentication
from rest_framework.exceptions import AuthenticationFailed
import logging

logger = logging.getLogger(__name__)

def get_user(request):
    """
    Get the user from the request based on token authentication.
    If token is expired (for CustomToken), return AnonymousUser.
    """
    # Don't authenticate if this is a request to public auth endpoints
    if request.path.startswith('/auth/') and request.path not in ['/auth/logout/']:
        return AnonymousUser()
        
    # Get the token from the request
    auth = TokenAuthentication()
    try:
        user_auth_tuple = auth.authenticate(request)
        if user_auth_tuple is not None:
            user, token = user_auth_tuple
            
            # Check if token is expired (if using CustomToken)
            if hasattr(token, 'is_expired') and token.is_expired:
                logger.info(f"Token expired for user {user.email}")
                return AnonymousUser()
            
            return user
    except AuthenticationFailed:
        pass
    except Exception as e:
        logger.error(f"Token authentication error: {str(e)}")
    
    return AnonymousUser()

class TokenAuthMiddleware:
    """
    Middleware that adds the user to the request object based on 
    token authentication with expiration check.
    """
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # Set user to request
        request.user = SimpleLazyObject(lambda: get_user(request))
        
        # Process the request
        response = self.get_response(request)
        
        return response

    def process_exception(self, request, exception):
        """
        Handle exceptions that may be raised during token authentication
        """
        if isinstance(exception, AuthenticationFailed):
            logger.error(f"Authentication failed: {str(exception)}")
        return None