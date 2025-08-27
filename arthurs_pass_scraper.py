#!/usr/bin/env python3
"""
Arthurs Pass Climbing Guide Scraper
Scrapes mountain and route data from https://www.arthurspass.com/index.php?page=59
"""

import requests
import json
import time
import os
import hashlib
from urllib.parse import urljoin
import re
import html.parser
import argparse
try:
    from bs4 import BeautifulSoup
    BEAUTIFULSOUP_AVAILABLE = True
except ImportError:
    BEAUTIFULSOUP_AVAILABLE = False
    print("BeautifulSoup not available, using basic HTML parsing")

from climbnz_matcher import ClimbNZMatcher


class ArthursPassScraper:
    def __init__(self, use_cache=True, clear_cache=False, limit_mountains=None):
        self.base_url = "https://www.arthurspass.com/"
        self.wiki_url = "https://www.arthurspass.com/index.php?page=59"
        self.cache_dir = ".cache"
        self.use_cache = use_cache
        self.limit_mountains = limit_mountains
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })
        self.mountains = []
        
        # Setup cache directory
        if self.use_cache:
            os.makedirs(self.cache_dir, exist_ok=True)
            if clear_cache:
                self.clear_cache()
    
    def clear_cache(self):
        """Clear the cache directory"""
        import shutil
        if os.path.exists(self.cache_dir):
            shutil.rmtree(self.cache_dir)
            os.makedirs(self.cache_dir, exist_ok=True)
            print("Cache cleared")
    
    def get_cache_key(self, url, data=None):
        """Generate cache key for URL and optional POST data"""
        cache_string = url
        if data:
            if isinstance(data, dict):
                # Sort keys for consistent caching
                cache_string += json.dumps(data, sort_keys=True)
            else:
                cache_string += str(data)
        return hashlib.md5(cache_string.encode()).hexdigest()
    
    def get_cached_content(self, url, data=None):
        """Get cached content if available"""
        if not self.use_cache:
            return None
            
        cache_key = self.get_cache_key(url, data)
        cache_file = os.path.join(self.cache_dir, f"{cache_key}.html")
        
        if os.path.exists(cache_file):
            with open(cache_file, 'r', encoding='utf-8') as f:
                return f.read()
        return None
    
    def cache_content(self, url, content, data=None):
        """Cache content for URL"""
        if not self.use_cache:
            return
            
        cache_key = self.get_cache_key(url, data)
        cache_file = os.path.join(self.cache_dir, f"{cache_key}.html")
        
        with open(cache_file, 'w', encoding='utf-8') as f:
            f.write(content)
        
    def get_page_content(self, url, return_cache_status=False):
        """Fetch page content with error handling and caching"""
        # Check cache first
        cached_content = self.get_cached_content(url)
        if cached_content:
            print(f"Using cached content for {url}")
            return (cached_content, True) if return_cache_status else cached_content
            
        try:
            print(f"Fetching {url}")
            response = self.session.get(url, timeout=30)
            response.raise_for_status()
            content = response.text
            
            # Always cache the content, even if request failed
            self.cache_content(url, content)
            print(f"Cached response for {url} ({len(content)} bytes)")
            return (content, False) if return_cache_status else content
        except requests.RequestException as e:
            print(f"Error fetching {url}: {e}")
            # Cache empty content for failed requests to avoid repeated attempts
            self.cache_content(url, "")
            return (None, False) if return_cache_status else None
    
    def post_page_content(self, url, data, return_cache_status=False):
        """POST request with caching"""
        # Check cache first
        cached_content = self.get_cached_content(url, data)
        if cached_content:
            print(f"Using cached POST response for {url}")
            return (cached_content, True) if return_cache_status else cached_content
            
        try:
            print(f"POSTing to {url}")
            response = self.session.post(url, data=data, timeout=30)
            response.raise_for_status()
            content = response.text
            
            # Always cache the content
            self.cache_content(url, content, data)
            print(f"Cached POST response for {url} ({len(content)} bytes)")
            return (content, False) if return_cache_status else content
        except requests.RequestException as e:
            print(f"Error POSTing to {url}: {e}")
            # Cache empty content for failed requests
            self.cache_content(url, "", data)
            return (None, False) if return_cache_status else None
            
    def extract_mountains_from_dropdown(self, html_content):
        """Extract mountain names from the dropdown menu"""
        mountains = []
        
        if BEAUTIFULSOUP_AVAILABLE:
            soup = BeautifulSoup(html_content, 'html.parser')
            # Look for select elements that might contain mountain options
            selects = soup.find_all('select')
            for select in selects:
                options = select.find_all('option')
                for option in options:
                    if option.get('value') and option.text.strip():
                        # Skip generic options like "Select Mountain"
                        text = option.text.strip()
                        if text and not text.lower().startswith('select'):
                            mountains.append({
                                'name': text,
                                'value': option.get('value')
                            })
        else:
            # Basic regex parsing for select/option elements
            select_pattern = r'<select[^>]*>(.*?)</select>'
            option_pattern = r'<option[^>]*value=["\']([^"\']*)["\'][^>]*>(.*?)</option>'
            
            selects = re.findall(select_pattern, html_content, re.DOTALL | re.IGNORECASE)
            for select_content in selects:
                options = re.findall(option_pattern, select_content, re.IGNORECASE)
                for value, text in options:
                    text = re.sub(r'<[^>]+>', '', text).strip()  # Remove HTML tags
                    if value and text and not text.lower().startswith('select'):
                        mountains.append({
                            'name': text,
                            'value': value
                        })
        
        return mountains
    
    def get_mountain_routes(self, mountain_value):
        """Get routes for a specific mountain by making AJAX requests"""
        if not mountain_value:
            return []
            
        # The website uses AJAX to load routes from wiki_select.php
        routes_url = urljoin(self.base_url, f"wiki_select.php?grab_routes={mountain_value}")
        
        content = self.get_page_content(routes_url)
        if not content:
            return []
        
        routes = []
        # Parse the options returned from the AJAX call
        if BEAUTIFULSOUP_AVAILABLE:
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(content, 'html.parser')
            options = soup.find_all('option')
            for option in options:
                value = option.get('value', '').strip()
                text = option.get_text().strip()
                if value and text and text != "Select Route":
                    routes.append({
                        'name': text,
                        'value': value
                    })
        else:
            # Regex parsing for options
            option_pattern = r'<option[^>]*value=["\']([^"\']*)["\'][^>]*>(.*?)</option>'
            options = re.findall(option_pattern, content, re.IGNORECASE)
            for value, text in options:
                text = re.sub(r'<[^>]+>', '', text).strip()  # Remove HTML tags
                if value and text and text != "Select Route":
                    routes.append({
                        'name': text,
                        'value': value
                    })
        
        return routes
    
    def get_route_details(self, mountain_value, route_value, return_content=False):
        """Get detailed information for a specific route"""
        if not mountain_value or not route_value:
            return {} if not return_content else ({}, "")
            
        # POST form data to get route details
        form_data = {
            'procode': 'ytrefvgrdfg1256',
            'task': 'mtnwikiget', 
            'mountain_name': mountain_value,
            'mountain_routes': route_value,
            'submit1': ' RETRIEVE '
        }
        
        if return_content:
            result = self.post_page_content(self.wiki_url, form_data, return_cache_status=True)
            if len(result) == 2:
                content, was_cached = result
            else:
                content, was_cached = result, False
        else:
            content = self.post_page_content(self.wiki_url, form_data)
            was_cached = False
            
        if not content:
            return {} if not return_content else ({}, "", False)
            
        # Generate route URL
        route_url = f"{self.base_url}index.php?page=59&mountain={mountain_value}&route={route_value}"
        
        # Extract route details from the returned HTML in reference format
        route_details = {
            'link': route_url,
            'name': '',
            'grade': None,
            'topo_ref': None,
            'image': None,
            'length': None,
            'pitches': None,
            'quality': None,
            'description': '',
            # Arthur's Pass specific fields
            'mountain': mountain_value,
            'route_value': route_value,
            'grades': {},
            'ascent_time': None,
            'route_section': None,
            'climb_height': None,
            'trad': None,
            'bolts': None,
            'route_image': None,
            'hi_res_image': None,
            'condition_image': None
        }
        
        # Parse all grading systems from the grades section
        # Extract all grades from the <ul> list within the grades section
        grades_match = re.search(r'<b>Grades:</b><ul[^>]*>(.*?)</ul>', content, re.DOTALL)
        if grades_match:
            grades_html = grades_match.group(1)
            
            # Find all grade entries
            grade_entries = re.findall(r'<li><b>([^:]+):</b>\s*([^<]+)</li>', grades_html)
            for grade_type, grade_value in grade_entries:
                # Clean up grade type (remove &nbsp; etc)
                grade_type = re.sub(r'&nbsp;', ' ', grade_type).strip()
                grade_value = grade_value.strip()
                
                if grade_value:  # Only store non-empty grades
                    route_details['grades'][grade_type] = grade_value
                    
                    # Map NZAC grade to main 'grade' field to match reference format
                    if grade_type == 'NZAC':
                        route_details['grade'] = grade_value
            
        # Extract route description
        desc_match = re.search(r'<b>Route Description:</b><br />\s*([^<]*(?:<br\s*/?>[^<]*)*)', content, re.DOTALL)
        if desc_match:
            description = desc_match.group(1).strip()
            # Clean up HTML entities and tags
            description = re.sub(r'<br\s*/?>', ' ', description)
            description = re.sub(r'&#109;', 'm', description)  # Replace &#109; with 'm'
            route_details['description'] = description.strip()
            
        # Extract additional route details
        ascent_match = re.search(r'<b>Ascent Time:</b>\s*([^<\n]+)', content)
        if ascent_match:
            route_details['ascent_time'] = ascent_match.group(1).strip()
            
        # Extract route section
        section_match = re.search(r'<b>Route Section:</b>\s*([^<\n]+)', content)
        if section_match:
            route_details['route_section'] = section_match.group(1).strip()
            
        # Extract climb height
        height_match = re.search(r'<b>Climb Height:</b>\s*([^<\n]+)', content)
        if height_match:
            height = height_match.group(1).strip()
            # Clean up HTML entities
            height = re.sub(r'&#109;', 'm', height)  # Replace &#109; with 'm'
            route_details['climb_height'] = height
            
        # Extract additional route metadata
        trad_match = re.search(r'<b>Trad:</b>\s*([^<\n]+)', content)
        if trad_match:
            route_details['trad'] = trad_match.group(1).strip()
            
        bolts_match = re.search(r'<b>Bolts:</b>\s*([^<\n]+)', content)
        if bolts_match:
            route_details['bolts'] = bolts_match.group(1).strip()
            
        # Extract images
        # 1. Route Image (both thumbnail and full-size link)
        route_img_match = re.search(r'<b>Route Image:</b><br /><a[^>]*href="([^"]+)"[^>]*title="([^"]*)"[^>]*><img src="([^"]+)"', content)
        if route_img_match:
            full_size_url = route_img_match.group(1)
            thumbnail_url = route_img_match.group(3)
            
            # Add base URL if relative
            if not full_size_url.startswith('http'):
                full_size_url = urljoin(self.base_url, full_size_url)
            if not thumbnail_url.startswith('http'):
                thumbnail_url = urljoin(self.base_url, thumbnail_url)
                
            # Set the main image field (using full-size URL)
            route_details['image'] = full_size_url
            
            # Also store in Arthur's Pass specific field
            route_details['route_image'] = {
                'full_size_url': full_size_url,
                'thumbnail_url': thumbnail_url,
                'title': route_img_match.group(2)
            }
            
        # 2. Hi-Res Image download link
        hires_match = re.search(r'<b>Hi-Res&nbsp;Image:</b><br /><a href=\'([^\']+)\' target=\'_blank\'>Download&nbsp;\(([^)]+)\)</a>', content)
        if hires_match:
            size = hires_match.group(2).strip()
            url = hires_match.group(1)
            
            # Clean up HTML entities
            size = re.sub(r'&nbsp;', ' ', size)
            
            # Add base URL if relative
            if not url.startswith('http'):
                url = urljoin(self.base_url, url)
                
            route_details['hi_res_image'] = {
                'url': url,
                'size': size
            }
            
        # 3. Condition Image
        condition_img_match = re.search(r'<b>Condition Image:</b><br />\s*<a[^>]*href="([^"]+)"[^>]*><img src="([^"]+)"', content)
        if condition_img_match:
            page_url = condition_img_match.group(1)
            thumbnail_url = condition_img_match.group(2)
            
            # Add base URL if relative
            if not page_url.startswith('http'):
                page_url = urljoin(self.base_url, page_url)
            if not thumbnail_url.startswith('http'):
                thumbnail_url = urljoin(self.base_url, thumbnail_url)
                
            route_details['condition_image'] = {
                'page_url': page_url,
                'thumbnail_url': thumbnail_url
            }
        
        if return_content:
            return route_details, content, was_cached
        return route_details
    
    def get_route_details_with_cache_status(self, mountain_value, route_value):
        """Get route details and return cache status for sleep optimization"""
        result = self.post_page_content(self.wiki_url, {
            'procode': 'ytrefvgrdfg1256',
            'task': 'mtnwikiget', 
            'mountain_name': mountain_value,
            'mountain_routes': route_value,
            'submit1': ' RETRIEVE '
        }, return_cache_status=True)
        
        if len(result) == 2:
            content, was_cached = result
        else:
            content, was_cached = result, False
            
        if not content:
            return {}, was_cached
            
        # Use the same processing logic as get_route_details
        route_url = f"{self.base_url}index.php?page=59&mountain={mountain_value}&route={route_value}"
        route_details = {
            'link': route_url,
            'name': '',
            'grade': None,
            'topo_ref': None,
            'image': None,
            'length': None,
            'pitches': None,
            'quality': None,
            'description': '',
            'mountain': mountain_value,
            'route_value': route_value,
            'grades': {},
            'ascent_time': None,
            'route_section': None,
            'climb_height': None,
            'trad': None,
            'bolts': None,
            'route_image': None,
            'hi_res_image': None,
            'condition_image': None
        }
        
        # Parse grades
        grades_match = re.search(r'<b>Grades:</b><ul[^>]*>(.*?)</ul>', content, re.DOTALL)
        if grades_match:
            grades_html = grades_match.group(1)
            grade_entries = re.findall(r'<li><b>([^:]+):</b>\s*([^<]+)</li>', grades_html)
            for grade_type, grade_value in grade_entries:
                grade_type = re.sub(r'&nbsp;', ' ', grade_type).strip()
                grade_value = grade_value.strip()
                
                if grade_value:
                    route_details['grades'][grade_type] = grade_value
                    if grade_type == 'NZAC':
                        route_details['grade'] = grade_value
        
        # Parse description
        desc_match = re.search(r'<b>Route Description:</b><br />\s*([^<]*(?:<br\s*/?>[^<]*)*)', content, re.DOTALL)
        if desc_match:
            description = desc_match.group(1).strip()
            description = re.sub(r'<br\s*/?>', ' ', description)
            description = re.sub(r'&#109;', 'm', description)
            route_details['description'] = description.strip()
            
        # Parse other route details
        ascent_match = re.search(r'<b>Ascent Time:</b>\s*([^<\n]+)', content)
        if ascent_match:
            route_details['ascent_time'] = ascent_match.group(1).strip()
            
        section_match = re.search(r'<b>Route Section:</b>\s*([^<\n]+)', content)
        if section_match:
            route_details['route_section'] = section_match.group(1).strip()
            
        height_match = re.search(r'<b>Climb Height:</b>\s*([^<\n]+)', content)
        if height_match:
            height = height_match.group(1).strip()
            height = re.sub(r'&#109;', 'm', height)
            route_details['climb_height'] = height
            
        trad_match = re.search(r'<b>Trad:</b>\s*([^<\n]+)', content)
        if trad_match:
            route_details['trad'] = trad_match.group(1).strip()
            
        bolts_match = re.search(r'<b>Bolts:</b>\s*([^<\n]+)', content)
        if bolts_match:
            route_details['bolts'] = bolts_match.group(1).strip()
            
        # Parse images
        route_img_match = re.search(r'<b>Route Image:</b><br /><a[^>]*href="([^"]+)"[^>]*title="([^"]*)"[^>]*><img src="([^"]+)"', content)
        if route_img_match:
            full_size_url = route_img_match.group(1)
            thumbnail_url = route_img_match.group(3)
            
            if not full_size_url.startswith('http'):
                full_size_url = urljoin(self.base_url, full_size_url)
            if not thumbnail_url.startswith('http'):
                thumbnail_url = urljoin(self.base_url, thumbnail_url)
                
            route_details['image'] = full_size_url
            route_details['route_image'] = {
                'full_size_url': full_size_url,
                'thumbnail_url': thumbnail_url,
                'title': route_img_match.group(2)
            }
            
        hires_match = re.search(r'<b>Hi-Res&nbsp;Image:</b><br /><a href=\'([^\']+)\' target=\'_blank\'>Download&nbsp;\(([^)]+)\)</a>', content)
        if hires_match:
            size = hires_match.group(2).strip()
            url = hires_match.group(1)
            
            size = re.sub(r'&nbsp;', ' ', size)
            
            if not url.startswith('http'):
                url = urljoin(self.base_url, url)
                
            route_details['hi_res_image'] = {
                'url': url,
                'size': size
            }
            
        condition_img_match = re.search(r'<b>Condition Image:</b><br />\s*<a[^>]*href="([^"]+)"[^>]*><img src="([^"]+)"', content)
        if condition_img_match:
            page_url = condition_img_match.group(1)
            thumbnail_url = condition_img_match.group(2)
            
            if not page_url.startswith('http'):
                page_url = urljoin(self.base_url, page_url)
            if not thumbnail_url.startswith('http'):
                thumbnail_url = urljoin(self.base_url, thumbnail_url)
                
            route_details['condition_image'] = {
                'page_url': page_url,
                'thumbnail_url': thumbnail_url
            }
        
        return route_details, was_cached
    
    def extract_mountain_info(self, mountain_data, content):
        """Extract mountain-level information from route content"""
        # Extract altitude
        altitude_match = re.search(r'<b>Altitude:</b>\s*([^<]+)', content)
        if altitude_match:
            altitude = altitude_match.group(1).strip()
            # Clean up HTML entities
            altitude = re.sub(r'&#109;', 'm', altitude)
            mountain_data['altitude'] = altitude
            
        # Extract NZTM coordinates
        nztm_match = re.search(r'<b>NZTM:</b>\s*E(\d+)&nbsp;N(\d+)', content)
        if nztm_match:
            easting = nztm_match.group(1)
            northing = nztm_match.group(2)
            mountain_data['nztm'] = {
                'easting': int(easting),
                'northing': int(northing)
            }
            
        # Extract lat/lon from TopoMap link and set as latlng array
        topomap_match = re.search(r'<b>TopoMap Link:</b>\s*<a href="[^"]*ll=([^,]+),([^&"]+)', content)
        if topomap_match:
            latitude = float(topomap_match.group(1))
            longitude = float(topomap_match.group(2))
            # Format as array like the reference JSON
            mountain_data['latlng'] = [str(latitude), str(longitude)]
            
        # Extract park
        park_match = re.search(r'<b>Park:</b>\s*([^<\n]+)', content)
        if park_match:
            mountain_data['park'] = park_match.group(1).strip()
    
    def scrape_mountain_data(self, mountain):
        """Scrape detailed data for a specific mountain - returns (mountain_data, any_network_requests_made)"""
        # Generate URL for this mountain (since Arthur's Pass doesn't have individual URLs)
        mountain_url = f"{self.base_url}index.php?page=59&mountain={mountain['value']}"
        
        mountain_data = {
            'link': mountain_url,
            'name': mountain['name'],
            'altitude': None,
            'access': None,
            'description': None,
            'latlng': None,
            'routes': [],
            'image': None,
            # Additional Arthur's Pass specific fields
            'mountain_value': mountain['value'],
            'park': None,
            'nztm': None
        }
        
        # Track if any network requests were made for this mountain
        any_network_requests = False
        
        # Get list of routes for this mountain
        routes = self.get_mountain_routes(mountain['value'])
        
        # Filter out "All routes" entries - these are summaries, not actual routes
        actual_routes = []
        all_routes_entry = None
        
        for route in routes:
            route_name = route.get('name', '').lower()
            if route_name.startswith('all routes'):
                all_routes_entry = route  # Save for mountain info extraction
                print(f"    Skipping summary entry: {route['name']}")
            else:
                actual_routes.append(route)
        
        # Get mountain-level information from "All routes" entry if available, otherwise first actual route
        mountain_info_extracted = False
        info_source_route = all_routes_entry if all_routes_entry else (actual_routes[0] if actual_routes else None)
        
        # Extract mountain info from the best available source first
        if not mountain_info_extracted and info_source_route:
            print(f"    Extracting mountain info from: {info_source_route['name']}")
            result = self.get_route_details(mountain['value'], info_source_route['value'], return_content=True)
            if len(result) == 3:
                _, content, _ = result
                if content:
                    self.extract_mountain_info(mountain_data, content)
                    mountain_info_extracted = True
        
        # Get detailed information for each actual route
        detailed_routes = []
        for i, route in enumerate(actual_routes):
            print(f"    Fetching route: {route['name']}")
            
            route_details, was_cached = self.get_route_details_with_cache_status(mountain['value'], route['value'])
            
            if route_details:
                # Merge route info with details
                route_details.update({
                    'name': route['name'],
                    'value': route['value']
                })
                detailed_routes.append(route_details)
            else:
                # Fallback to basic route info
                detailed_routes.append(route)
            
            # Track if any network request was made
            if not was_cached:
                any_network_requests = True
            
            # Only sleep if we made an actual network request (not cached)
            if not was_cached:
                print(f"      Sleeping 0.5s (network request made)")
                time.sleep(0.5)
            else:
                print(f"      No sleep needed (cached response)")
        
        mountain_data['routes'] = detailed_routes
        return mountain_data, any_network_requests
    
    def scrape_all_mountains(self):
        """Main scraping method"""
        print("Fetching main page...")
        html_content = self.get_page_content(self.wiki_url)
        
        if not html_content:
            print("Failed to fetch main page")
            return []
            
        print("Extracting mountain list...")
        mountains = self.extract_mountains_from_dropdown(html_content)
        
        if not mountains:
            print("No mountains found in dropdown")
            return []
            
        print(f"Found {len(mountains)} mountains")
        
        # Apply limit if specified
        if self.limit_mountains:
            mountains = mountains[:self.limit_mountains]
            print(f"Limiting to first {len(mountains)} mountains")
        
        all_mountain_data = []
        for i, mountain in enumerate(mountains, 1):
            print(f"Processing {i}/{len(mountains)}: {mountain['name']}")
            mountain_data, any_network_requests = self.scrape_mountain_data(mountain)
            all_mountain_data.append(mountain_data)
            
            # Only sleep between mountains if network requests were made
            if any_network_requests:
                print(f"  Sleeping 1s (network requests made for this mountain)")
                time.sleep(1)
            else:
                print(f"  No sleep needed (all cached responses for this mountain)")
        
        # Convert to object keyed by URLs (matching reference format)
        mountains_by_url = {}
        for mountain in all_mountain_data:
            url = mountain['link']
            mountains_by_url[url] = mountain
        
        self.mountains = mountains_by_url
        return mountains_by_url
    
    def save_to_json(self, filename="arthurs_pass_mountains.json"):
        """Save scraped data to JSON file"""
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(self.mountains, f, indent=2, ensure_ascii=False)
        print(f"Data saved to {filename}")
    
    def print_summary(self):
        """Print a summary of scraped data"""
        if not self.mountains:
            print("No data to summarize")
            return
            
        print(f"\nScraping Summary:")
        print(f"Total mountains: {len(self.mountains)}")
        
        total_routes = sum(len(m.get('routes', [])) for m in self.mountains.values())
        print(f"Total routes: {total_routes}")
        
        print(f"\nMountains found:")
        mountain_list = list(self.mountains.values())[:10]  # Show first 10
        for mountain in mountain_list:
            route_count = len(mountain.get('routes', []))
            print(f"  - {mountain['name']} ({route_count} routes)")
        
        if len(self.mountains) > 10:
            print(f"  ... and {len(self.mountains) - 10} more")


def main():
    parser = argparse.ArgumentParser(description='Scrape Arthurs Pass Climbing Guide')
    parser.add_argument('--no-cache', action='store_true', help='Disable caching')
    parser.add_argument('--clear-cache', action='store_true', help='Clear cache before running')
    parser.add_argument('--output', '-o', default='arthurs_pass_mountains.json', help='Output file name')
    parser.add_argument('--limit', '-l', type=int, help='Limit number of mountains to scrape (for testing)')
    parser.add_argument('--match-climbnz', type=str, help='Path to ClimbNZ mountains.json file for fuzzy matching')
    parser.add_argument('--no-climbnz', action='store_true', help='Skip ClimbNZ fuzzy matching (matching is done by default)')
    
    args = parser.parse_args()
    
    scraper = ArthursPassScraper(
        use_cache=not args.no_cache, 
        clear_cache=args.clear_cache,
        limit_mountains=args.limit
    )
    
    print("Starting Arthurs Pass Climbing Guide scraper...")
    mountains = scraper.scrape_all_mountains()
    
    if mountains:
        # Handle ClimbNZ matching (default behavior)
        if not args.no_climbnz:
            print("\nPerforming ClimbNZ fuzzy matching...")
            
            matcher = ClimbNZMatcher()
            
            # Use local file if provided, otherwise download
            if args.match_climbnz:
                if matcher.load_climbnz_data(args.match_climbnz):
                    mountains = matcher.add_climbnz_matches(mountains)
                else:
                    print("Failed to load local ClimbNZ data, trying download...")
                    if matcher.download_climbnz_data():
                        mountains = matcher.add_climbnz_matches(mountains)
            else:
                # Default: download ClimbNZ data
                if matcher.download_climbnz_data():
                    mountains = matcher.add_climbnz_matches(mountains)
        else:
            print("\nSkipping ClimbNZ fuzzy matching (--no-climbnz specified)")
        
        scraper.save_to_json(args.output)
        scraper.print_summary()
    else:
        print("No data was scraped")


if __name__ == "__main__":
    main()