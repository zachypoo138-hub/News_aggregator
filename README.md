

An offline-first news aggregator that pulls from Iranian, Russian, Chinese, US investigative, and regional independent sources to provide a complete picture of Iran conflict and US military news.

## Features

- **5 diverse sources**: Press TV (Iran), Al-Monitor (regional), The Intercept (US), RT (Russia), Xinhua (China)
- **Offline-ready**: Downloads full article content into a single HTML file
- **Balanced fetching**: 8 articles per source ensures diverse perspectives
- **Source filtering**: Click tags to view one source at a time
- **Date filtering**: Only articles from last 48 hours

## Quick Start

```bash
# Clone the repo
git clone https://github.com/YOUR_USERNAME/news-aggregator.git
cd news-aggregator

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install feedparser requests beautifulsoup4 readability-lxml

# Run the aggregator
python Foursources.def.py
