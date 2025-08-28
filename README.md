# Arthur's Pass Climbing Guide Scraper

A comprehensive scraper for the [Arthur's Pass Climbing Guide WIKI](https://www.arthurspass.com/index.php?page=59) that extracts detailed mountain and route data with automatic fuzzy matching to ClimbNZ entries.

## Features

### Core Scraping
- **124 Mountains**: Complete coverage of Arthur's Pass region peaks
- **Comprehensive Route Data**: Grades, descriptions, ascent times, technical details
- **Multiple Grading Systems**: NZAC, Seriousness, Old Alpine, UIAA grades
- **Geographic Coordinates**: Both NZTM and Lat/Lon coordinates for all mountains
- **Images**: Route photos, hi-res downloads, and condition images with full URLs
- **Caching System**: Efficient `.cache/` directory prevents repeated downloads

### ClimbNZ Integration
- **Fuzzy Matching**: Smart linking to existing ClimbNZ mountain database
- **Name Similarity**: Intelligent matching with climbing term normalization
- **Geographic Proximity**: Haversine distance calculations for location matching
- **Route Matching**: Connects similar routes between databases

### Data Format
- **ClimbNZ Compatible**: JSON structure aligns with [nz-mountains](https://github.com/fallaciousreasoning/nz-mountains) format
- **Extended Fields**: Additional Arthur's Pass specific data (NZTM coords, route sections, etc.)
- **URL-Keyed Objects**: Same structure as reference ClimbNZ data

## Installation

```bash
git clone <repository-url>
cd arthurs-pass-scraper

# Install dependencies (optional, works with basic Python)
pip install requests beautifulsoup4 lxml
```

## Usage

### Basic Scraping (includes ClimbNZ matching by default)
```bash
# Scrape all mountains with ClimbNZ matching
python3 arthurs_pass_scraper.py --output arthurs_pass_data.json

# Test with limited mountains  
python3 arthurs_pass_scraper.py --limit 5 --output test_data.json

# Clear cache and rescrape
python3 arthurs_pass_scraper.py --clear-cache --output fresh_data.json

# Skip ClimbNZ matching if desired
python3 arthurs_pass_scraper.py --no-climbnz --output no_matching_data.json
```

### Custom ClimbNZ Data
```bash
# Use local ClimbNZ file instead of downloading
python3 arthurs_pass_scraper.py --match-climbnz local_mountains.json --output custom_data.json
```

### Command Line Options
```
--output, -o          Output JSON file name (default: arthurs_pass_mountains.json)
--limit, -l          Limit number of mountains (for testing)
--clear-cache        Clear cache before running
--no-cache          Disable caching
--match-climbnz     Path to local ClimbNZ JSON file (otherwise downloads automatically)
--no-climbnz        Skip ClimbNZ fuzzy matching entirely
```

## Output Format

The scraper produces JSON data compatible with the ClimbNZ format:

```json
{
  "https://www.arthurspass.com/index.php?page=59&mountain=Anderson_Peak": {
    "link": "https://www.arthurspass.com/index.php?page=59&mountain=Anderson_Peak",
    "name": "Anderson Peak",
    "altitude": "1840m",
    "latlng": ["-42.883763", "171.490574"],
    "routes": [
      {
        "link": "https://www.arthurspass.com/index.php?page=59&mountain=Anderson_Peak&route=325",
        "name": "From Hunts Creek Hut", 
        "grade": "1+",
        "description": "Route description...",
        "grades": {
          "NZAC": "1+",
          "Seriousness": "I",
          "Old Alpine": "1+",
          "UIAA": "F"
        },
        "ascent_time": "3.5hrs",
        "climb_height": "960m",
        "image": "https://www.arthurspass.com/srcr4.php?id=147"
      }
    ],
    "nztm": {"easting": 1476728, "northing": 5250994},
    "park": "Arthur's Pass National Park",
    "climbnz_match": {
      "url": "https://climbnz.org.nz/nz/si/arthurs-pass/barron-ridge/anderson-pk",
      "name": "Anderson Pk",
      "name_similarity": 0.8,
      "distance_km": 0.005
    }
  }
}
```

## Architecture

- **`arthurs_pass_scraper.py`**: Main scraper with HTTP caching and data extraction
- **`climbnz_matcher.py`**: Separate fuzzy matching module for ClimbNZ integration
- **`.cache/`**: Directory containing cached HTTP responses
- **`.github/workflows/`**: Automated weekly updates via GitHub Actions

## Automated Updates

The repository includes a GitHub Actions workflow that:

- **Runs weekly on Tuesdays** at 2:00 AM UTC
- **Clears cache** and rescapes fresh data  
- **Downloads latest ClimbNZ data** for fuzzy matching
- **Commits and pushes** changes if data has been updated
- **Creates detailed summaries** of scraping results
- **Can be triggered manually** via GitHub interface

## Fuzzy Matching Algorithm

### Mountain Matching
- **Name similarity**: 70% weight using Jaccard similarity with climbing term normalization
- **Geographic proximity**: 30% weight using Haversine distance (1km = perfect, decreasing to 10km)
- **Minimum thresholds**: Name ≥30%, Distance ≥10% for valid matches

### Route Matching  
- **Name similarity**: Routes matched within confirmed mountain matches
- **Minimum threshold**: 40% similarity required
- **Climbing term aware**: Normalizes common route naming patterns

## Data Quality

The scraper extracts comprehensive climbing information:

- ✅ **All 124 mountains** in Arthur's Pass region
- ✅ **Complete route details** with technical grades and descriptions
- ✅ **Geographic precision** with both coordinate systems
- ✅ **Visual resources** with full image URLs
- ✅ **Cross-reference matching** with ClimbNZ database
- ✅ **Cached requests** for efficient re-running
- ✅ **Error handling** and graceful fallbacks

## Contributing

This scraper respects the Arthur's Pass website with:
- Reasonable delays between requests
- Comprehensive caching to minimize repeat downloads
- User-Agent headers for identification
- Error handling and graceful failures

For issues or improvements, please check existing functionality and test with `--limit` before running full scrapes.