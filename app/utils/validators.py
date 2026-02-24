"""Validation utilities for URLs and IPs."""
import ipaddress
import re
from typing import Optional
from urllib.parse import urlparse


# Private IP ranges to block (SSRF protection)
PRIVATE_IP_RANGES = [
    ipaddress.IPv4Network('10.0.0.0/8'),
    ipaddress.IPv4Network('172.16.0.0/12'),
    ipaddress.IPv4Network('192.168.0.0/16'),
    ipaddress.IPv4Network('127.0.0.0/8'),
    ipaddress.IPv4Network('169.254.0.0/16'),  # Link-local
]


def is_private_ip(ip: str) -> bool:
    """
    Check if an IP address is in a private range.
    
    Args:
        ip: IP address string
        
    Returns:
        True if IP is private/local, False otherwise
    """
    try:
        ip_obj = ipaddress.ip_address(ip)
        # Check if IPv4 is in private ranges
        if isinstance(ip_obj, ipaddress.IPv4Address):
            return any(ip_obj in network for network in PRIVATE_IP_RANGES)
        # Check if IPv6 is link-local or loopback
        if isinstance(ip_obj, ipaddress.IPv6Address):
            return ip_obj.is_link_local or ip_obj.is_loopback
    except ValueError:
        # Invalid IP format
        return True
    
    return False


def is_safe_url(url: str) -> tuple[bool, Optional[str]]:
    """
    Validate that a URL is safe to fetch (SSRF protection).
    
    Args:
        url: URL string to validate
        
    Returns:
        Tuple of (is_safe, error_message)
        is_safe: True if URL is safe, False otherwise
        error_message: Error description if not safe
    """
    try:
        parsed = urlparse(url)
        
        # Must have scheme
        if not parsed.scheme:
            return False, "URL must have a scheme (http/https)"
        
        # Only allow http and https
        if parsed.scheme not in ['http', 'https']:
            return False, f"Unsupported scheme: {parsed.scheme}. Only http/https allowed"
        
        # Must have netloc (hostname)
        if not parsed.netloc:
            return False, "URL must have a hostname"
        
        # Block localhost variations
        hostname_lower = parsed.netloc.lower()
        if hostname_lower in ['localhost', '127.0.0.1', '0.0.0.0']:
            return False, "Localhost URLs are not allowed"
        
        # Block hostnames that look like private IPs
        if re.match(r'^127\.|^192\.168\.|^10\.|^172\.(1[6-9]|2[0-9]|3[0-1])\.', parsed.netloc):
            return False, "Private IP ranges are not allowed"
        
        # Resolve hostname to IP and check if private
        try:
            import socket
            ip = socket.gethostbyname(parsed.hostname)
            if is_private_ip(ip):
                return False, f"Hostname resolves to private IP: {ip}"
        except socket.gaierror:
            # Could not resolve hostname - allow it, DNS will fail later if invalid
            pass
        
        return True, None
        
    except Exception as e:
        return False, f"Invalid URL format: {str(e)}"


def validate_file_extension(filename: str, allowed_extensions: list[str]) -> bool:
    """
    Validate file extension.
    
    Args:
        filename: Name of the file
        allowed_extensions: List of allowed extensions (e.g., ['.pdf', '.txt'])
        
    Returns:
        True if extension is allowed
    """
    if not filename:
        return False
    
    # Extract extension from filename
    if '.' not in filename:
        return False
    
    # Get the extension (everything after the last dot)
    ext = '.' + filename.rsplit('.', 1)[-1].lower()
    
    # Normalize allowed extensions to lowercase
    allowed_lower = [e.lower() for e in allowed_extensions]
    
    return ext in allowed_lower
