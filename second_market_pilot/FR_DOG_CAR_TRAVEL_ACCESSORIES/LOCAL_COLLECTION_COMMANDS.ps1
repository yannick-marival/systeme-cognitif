# Run from C:\Users\travail\systeme-cognitif after installing the patch.
# Secrets stay in local .env; this script never prints them.

$ErrorActionPreference = "Stop"

python .\run_second_market_preflight.py
python .\run_second_market_collection.py ebay --confirm-network --limit 50 --pages-per-topic 1
python .\run_second_market_collection.py youtube --confirm-network --videos-per-query 10 --comment-pages-per-video 1 --no-replies

Write-Host "Google Trends still requires the manual CSV described in:"
Write-Host "second_market_pilot\FR_DOG_CAR_TRAVEL_ACCESSORIES\GOOGLE_TRENDS_MANUAL_EXPORT.md"

# After the CSV has been converted:
python .\run_second_market_collection.py validate
python .\run_second_market_discovery.py --confirm-profiled-discovery
