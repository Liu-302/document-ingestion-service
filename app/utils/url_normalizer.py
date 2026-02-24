"""URL normalization utilities for intelligent document fetching."""
import re
from typing import Tuple
from urllib.parse import urlparse, parse_qs

from app.utils.logging import get_logger

logger = get_logger(__name__)


def normalize_sec_url(url: str) -> Tuple[str, str]:
    """
    Normalize SEC EDGAR URLs to prefer plain text versions.
    
    For XBRL viewer URLs (which require JavaScript), automatically convert
    to the plain text (.txt) version for better content extraction.
    
    Args:
        url: Original URL
        
    Returns:
        Tuple of (normalized_url, conversion_note)
        
    Examples:
        >>> normalize_sec_url("https://www.sec.gov/ix?doc=/Archives/edgar/data/320193/000032019325000079/aapl-20250927.htm")
        ("https://www.sec.gov/Archives/edgar/data/320193/000032019325000079/0000320193-25-000079.txt", 
         "Converted XBRL viewer to plain text")
    """
    # Check if this is an SEC XBRL viewer URL
    # Pattern: https://www.sec.gov/ix?doc=/Archives/edgar/data/.../filename.htm
    if "sec.gov/ix?" in url and "doc=" in url:
        parsed = urlparse(url)
        query_params = parse_qs(parsed.query)
        
        if "doc" in query_params:
            doc_path = query_params["doc"][0]
            
            # Extract the accession number from the path
            # Example path: /Archives/edgar/data/320193/000032019325000079/aapl-20250927.htm
            # Also handle: /Archives/edgar/data/0000789019/000095017025100235/msft-20250630.htm
            # We need to convert to: /Archives/edgar/data/320193/000032019325000079/0000320193-25-000079.txt
            
            # Match CIK (with or without leading zeros) and 18-digit accession
            match = re.search(
                r'/Archives/edgar/data/(\d+)/(\d{18})/[^/]+\.htm',
                doc_path
            )
            
            if match:
                cik = match.group(1)
                accession = match.group(2)
                
                # Format accession number: XXXXXXXXXX-YY-ZZZZZZ
                formatted_accession = f"{accession[:10]}-{accession[10:12]}-{accession[12:]}"
                
                # Build plain text URL (keep original CIK format)
                txt_url = (
                    f"https://www.sec.gov/Archives/edgar/data/{cik}/"
                    f"{accession}/{formatted_accession}.txt"
                )
                
                logger.info(
                    "Converted SEC XBRL viewer URL to plain text",
                    original_url=url,
                    converted_url=txt_url,
                    cik=cik,
                    accession=formatted_accession
                )
                
                return txt_url, "Converted SEC XBRL viewer to plain text version"
    
    # Check if this is an .htm EDGAR filing (not XBRL viewer but still HTML)
    # These can also be converted to .txt for better extraction
    if "sec.gov/Archives/edgar/data/" in url and url.endswith(".htm"):
        # Try to convert any .htm SEC filing to .txt
        match = re.search(
            r'(https://www\.sec\.gov/Archives/edgar/data/\d+/\d{18})/([^/]+)\.htm$',
            url
        )
        
        if match:
            base_path = match.group(1)
            filename = match.group(2)
            
            # If filename looks like an accession number (10 digits - 2 digits - 6 digits)
            # use it directly, otherwise try to extract from the path
            if re.match(r'\d{10}-\d{2}-\d{6}', filename):
                txt_url = f"{base_path}/{filename}.txt"
            else:
                # Extract accession from path
                accession_match = re.search(r'/(\d{18})/', url)
                if accession_match:
                    accession = accession_match.group(1)
                    formatted_accession = f"{accession[:10]}-{accession[10:12]}-{accession[12:]}"
                    txt_url = f"{base_path}/{formatted_accession}.txt"
                else:
                    # Can't determine accession, return original
                    return url, ""
            
            logger.info(
                "Converted SEC HTML filing to plain text",
                original_url=url,
                converted_url=txt_url
            )
            
            return txt_url, "Converted SEC HTML filing to plain text version"
    
    # Not an SEC URL that needs conversion
    return url, ""
