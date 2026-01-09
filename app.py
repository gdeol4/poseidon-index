import logging
from flask import Flask, render_template, jsonify
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

app = Flask(__name__)

# Try multiple API endpoints
POSEIDON_API_URLS = [
    "https://poseidon-adm.shh.mpg.de/api",
    "http://poseidon-adm.shh.mpg.de/api",
    "https://poseidon.eva.mpg.de/api",
]

# Create session with retry strategy
def create_session():
    session = requests.Session()
    retry = Retry(
        total=2,
        backoff_factor=0.5,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["GET"]
    )
    adapter = HTTPAdapter(max_retries=retry)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    return session


@app.route('/')
def index():
    """Main dashboard."""
    return render_template('index.html')


@app.route('/api/scan')
def scan():
    """Scan Poseidon API and count packages."""
    try:
        logger.info("Starting package scan...")
        session = create_session()
        
        # Try each API endpoint
        last_error = None
        for base_url in POSEIDON_API_URLS:
            try:
                url = f"{base_url}/packages"
                logger.info(f"Trying {url}...")
                response = session.get(url, timeout=10)
                response.raise_for_status()
                data = response.json()
                
                # The API returns a list of packages
                package_count = len(data) if isinstance(data, list) else data.get('count', 0)
                
                logger.info(f"Found {package_count} packages at {base_url}")
                return jsonify({
                    'success': True,
                    'count': package_count,
                    'source': base_url
                })
            except Exception as e:
                last_error = e
                logger.warning(f"Failed to reach {base_url}: {e}")
                continue
        
        # If we get here, none of the endpoints worked
        raise last_error if last_error else Exception("No API endpoints available")
        
    except requests.exceptions.ConnectionError as e:
        logger.error(f"Connection error: {e}")
        return jsonify({
            'success': False,
            'error': f'Network error: Cannot reach Poseidon API. DNS resolution failed for poseidon-adm.shh.mpg.de. Check your network settings or firewall.'
        }), 503
    except requests.exceptions.Timeout as e:
        logger.error(f"Timeout error: {e}")
        return jsonify({
            'success': False,
            'error': 'Request timeout: Poseidon API took too long to respond.'
        }), 504
    except requests.exceptions.RequestException as e:
        logger.error(f"Request error: {e}")
        return jsonify({
            'success': False,
            'error': f'Request failed: {str(e)}'
        }), 500
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        return jsonify({
            'success': False,
            'error': f'Unexpected error: {str(e)}'
        }), 500


if __name__ == '__main__':
    app.run(debug=True, port=5000)
