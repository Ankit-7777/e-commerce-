import logging
import traceback
from django.utils.deprecation import MiddlewareMixin

class ErrorLoggingMiddleware(MiddlewareMixin):
    def process_exception(self, request, exception):
        """
        Logs any exceptions that occur during request processing.
        """
        # Get the root logger
        logger = logging.getLogger()
        
        # Extract user information if available
        user_info = "Anonymous User"
        if hasattr(request, 'user') and request.user.is_authenticated:
            user_info = f"User ID: {request.user.id}"
        
        # Log request information
        request_info = {
            'method': request.method,
            'path': request.path,
            'user': user_info,
            'ip': request.META.get('REMOTE_ADDR', 'unknown'),
        }
        
        # Log the exception with all collected information
        logger.error(
            f"Exception in {request.method} {request.path}: {exception}\n"
            f"Request Info: {request_info}",
            exc_info=True
        )
        
        # Let Django's default exception handling continue
        return None