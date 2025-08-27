#!/usr/bin/env python3
"""
Quick test of the Arthurs Pass scraper
"""

from arthurs_pass_scraper import ArthursPassScraper

def test_basic_fetch():
    scraper = ArthursPassScraper(use_cache=True, clear_cache=False)
    
    print("Testing basic page fetch...")
    content = scraper.get_page_content(scraper.wiki_url)
    
    if content:
        print(f"Successfully fetched {len(content)} bytes")
        print(f"First 500 chars: {content[:500]}")
        
        # Try to extract mountains
        mountains = scraper.extract_mountains_from_dropdown(content)
        print(f"Found {len(mountains)} mountains")
        
        if mountains:
            print("First 10 mountains:")
            for i, mountain in enumerate(mountains[:10]):
                print(f"  {i+1}. {mountain['name']} (value: {mountain['value']})")
        
        return True
    else:
        print("Failed to fetch content")
        return False

if __name__ == "__main__":
    test_basic_fetch()