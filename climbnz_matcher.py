#!/usr/bin/env python3
"""
ClimbNZ Fuzzy Matching Module
Provides functionality to match Arthur's Pass climbing data with ClimbNZ database
"""

import json
import math
import requests


class ClimbNZMatcher:
    def __init__(self):
        self.climbnz_data = {}
    
    def load_climbnz_data(self, file_path):
        """Load ClimbNZ data from local file"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                self.climbnz_data = json.load(f)
            print(f"Loaded {len(self.climbnz_data)} ClimbNZ entries from {file_path}")
            return True
        except (FileNotFoundError, json.JSONDecodeError) as e:
            print(f"Error loading ClimbNZ data: {e}")
            return False
    
    def download_climbnz_data(self):
        """Download ClimbNZ data from GitHub repository"""
        url = "https://raw.githubusercontent.com/fallaciousreasoning/nz-mountains/master/mountains.json"
        try:
            print("Downloading ClimbNZ data...")
            response = requests.get(url, timeout=60)
            response.raise_for_status()
            self.climbnz_data = response.json()
            print(f"Downloaded {len(self.climbnz_data)} ClimbNZ entries")
            return True
        except requests.RequestException as e:
            print(f"Error downloading ClimbNZ data: {e}")
            return False
    
    def calculate_distance(self, lat1, lon1, lat2, lon2):
        """Calculate distance between two lat/lon points in kilometers using Haversine formula"""
        R = 6371  # Earth's radius in kilometers
        
        lat1, lon1, lat2, lon2 = map(math.radians, [lat1, lon1, lat2, lon2])
        
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        
        a = math.sin(dlat/2)**2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon/2)**2
        c = 2 * math.asin(math.sqrt(a))
        
        return R * c
    
    def name_similarity(self, name1, name2):
        """Calculate name similarity using enhanced matching logic"""
        if not name1 or not name2:
            return 0.0
            
        # Normalize names: lowercase, remove common words, clean whitespace, handle spacing
        def normalize_name(name):
            name = name.lower().strip()
            
            # Handle directional spacing variations
            directional_replacements = {
                'south west': 'southwest',
                'south east': 'southeast', 
                'north west': 'northwest',
                'north east': 'northeast',
                'south-west': 'southwest',
                'south-east': 'southeast',
                'north-west': 'northwest', 
                'north-east': 'northeast'
            }
            
            for old, new in directional_replacements.items():
                name = name.replace(old, new)
            
            # Remove common mountain/climbing terms
            removals = [
                'mount', 'mt', 'peak', 'ridge', 'buttress', 'face', 'wall', 
                'spire', 'needle', 'rock', 'rocks', 'crag', 'cliff', 'tower',
                'dome', 'point', 'knob', 'hill', 'bluff'
            ]
            words = name.split()
            words = [w for w in words if w not in removals]
            return ' '.join(words)
        
        norm1 = normalize_name(name1)
        norm2 = normalize_name(name2)
        
        # Exact match
        if norm1 == norm2:
            return 1.0
            
        # Check if one contains the other
        if norm1 in norm2 or norm2 in norm1:
            return 0.8
            
        # Simple word overlap (Jaccard similarity)
        words1 = set(norm1.split())
        words2 = set(norm2.split())
        
        if not words1 or not words2:
            return 0.0
            
        intersection = len(words1.intersection(words2))
        union = len(words1.union(words2))
        
        return intersection / union if union > 0 else 0.0
    
    def find_matching_mountain(self, ap_mountain):
        """Find the best matching mountain in ClimbNZ data"""
        if not self.climbnz_data:
            return None
            
        best_match = None
        best_score = 0.0
        
        ap_name = ap_mountain.get('name', '')
        ap_latlng = ap_mountain.get('latlng')
        
        if not ap_latlng or len(ap_latlng) != 2:
            return None
            
        try:
            ap_lat = float(ap_latlng[0])
            ap_lon = float(ap_latlng[1])
        except (ValueError, TypeError):
            return None
        
        for url, cnz_mountain in self.climbnz_data.items():
            cnz_name = cnz_mountain.get('name', '')
            cnz_latlng = cnz_mountain.get('latlng')
            
            if not cnz_latlng or len(cnz_latlng) != 2:
                continue
                
            try:
                cnz_lat = float(cnz_latlng[0])
                cnz_lon = float(cnz_latlng[1])
            except (ValueError, TypeError):
                continue
            
            # Calculate name similarity
            name_score = self.name_similarity(ap_name, cnz_name)
            
            # Calculate distance (closer = higher score)
            distance_km = self.calculate_distance(ap_lat, ap_lon, cnz_lat, cnz_lon)
            # Convert to score: 1.0 if within 1km, decreasing to 0 at 10km
            distance_score = max(0.0, 1.0 - (distance_km - 1.0) / 9.0) if distance_km >= 1.0 else 1.0
            
            # Combined score: 70% name similarity, 30% distance proximity
            combined_score = 0.7 * name_score + 0.3 * distance_score
            
            # Require minimum thresholds
            if name_score >= 0.3 and distance_score >= 0.1 and combined_score > best_score:
                best_match = {
                    'url': url,
                    'mountain': cnz_mountain,
                    'name_score': name_score,
                    'distance_score': distance_score,
                    'combined_score': combined_score,
                    'distance_km': distance_km
                }
                best_score = combined_score
        
        return best_match
    
    def find_matching_routes(self, ap_routes, cnz_routes):
        """Find matching routes between Arthur's Pass and ClimbNZ"""
        matches = []
        
        for ap_route in ap_routes:
            ap_route_name = ap_route.get('name', '')
            best_match = None
            best_score = 0.0
            
            for cnz_route in cnz_routes:
                cnz_route_name = cnz_route.get('name', '')
                
                name_score = self.name_similarity(ap_route_name, cnz_route_name)
                
                if name_score > best_score and name_score >= 0.4:  # Minimum similarity threshold
                    best_match = {
                        'climbnz_route': cnz_route,
                        'similarity': name_score
                    }
                    best_score = name_score
            
            if best_match:
                matches.append({
                    'arthurs_pass_route': ap_route,
                    'match': best_match
                })
        
        return matches
    
    def add_climbnz_matches(self, ap_data):
        """Add ClimbNZ matching information to Arthur's Pass data"""
        if not self.climbnz_data:
            print("No ClimbNZ data loaded for matching")
            return ap_data
            
        matches_found = 0
        route_matches_found = 0
        
        for url, ap_mountain in ap_data.items():
            # Find matching mountain
            mountain_match = self.find_matching_mountain(ap_mountain)
            
            if mountain_match:
                matches_found += 1
                ap_mountain['climbnz_match'] = {
                    'url': mountain_match['url'],
                    'name': mountain_match['mountain']['name'],
                    'name_similarity': mountain_match['name_score'],
                    'distance_km': mountain_match['distance_km'],
                    'combined_score': mountain_match['combined_score']
                }
                
                # Find matching routes if mountain matches
                cnz_routes = mountain_match['mountain'].get('routes', [])
                ap_routes = ap_mountain.get('routes', [])
                
                if cnz_routes and ap_routes:
                    route_matches = self.find_matching_routes(ap_routes, cnz_routes)
                    
                    # Add route matching info to AP routes
                    for route_match in route_matches:
                        ap_route = route_match['arthurs_pass_route']
                        cnz_match = route_match['match']
                        
                        ap_route['climbnz_route_match'] = {
                            'url': cnz_match['climbnz_route'].get('link'),
                            'name': cnz_match['climbnz_route'].get('name'),
                            'similarity': cnz_match['similarity']
                        }
                        route_matches_found += 1
        
        print(f"Found {matches_found} mountain matches and {route_matches_found} route matches")
        return ap_data